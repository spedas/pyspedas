import os
import re
import sys
import warnings
import requests
import time
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import logging
import fnmatch
import datetime
import fsspec
from contextlib import contextmanager
from importlib.metadata import version, PackageNotFoundError

from pathlib import Path
from shutil import copyfileobj, copy
from tempfile import NamedTemporaryFile
from html.parser import HTMLParser
from netCDF4 import Dataset
from cdflib import CDF
from time import sleep
from .rate_connection_quality import rate_connection_quality
from .last_version_per_identity import last_version_per_identity


class LoggingRetry(Retry):
    """Log HTTP status retries while preserving urllib3 retry behavior."""

    def increment(
        self,
        method=None,
        url=None,
        response=None,
        error=None,
        _pool=None,
        _stacktrace=None,
    ):
        new_retry = super().increment(
            method=method,
            url=url,
            response=response,
            error=error,
            _pool=_pool,
            _stacktrace=_stacktrace,
        )

        if response is not None and response.status in self.status_forcelist:
            retry_after = response.headers.get("Retry-After")
            # Delay for a bit, even if we would otherwise retry immediately
            # May help with LASP servers that send no Retry-After
            time.sleep(5)
            logging.warning(
                "HTTP %d from %s; retrying request "
                "(retries remaining: %s, Retry-After: %s)",
                response.status,
                url,
                new_retry.total,
                retry_after if retry_after is not None else "not provided",
            )

        return new_retry


def configure_retry_session(session=None):
    """Create or configure a requests session with PySPEDAS HTTP retries.

    Existing session state, including authentication, cookies, and headers, is
    preserved when a session is supplied.
    """
    if session is None:
        session = requests.Session()

    retries = LoggingRetry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session.mount("http://", HTTPAdapter(max_retries=retries))
    session.mount("https://", HTTPAdapter(max_retries=retries))
    return session


def is_fsspec_uri(uri):
    """
    See if uri is something fsspec can handle.
    Pulled from Pandas:
        https://github.com/pandas-dev/pandas/blob/main/pandas/io/common.py#L291
    """
    _RFC3896_ = re.compile(r"^[A-Za-z][A-Za-z0-9+\-+.]*://")
    return (
            isinstance(uri, str)
            and bool(_RFC3896_.match(uri))
            and not uri.startswith(("http://", "https://"))
    )


def _close_filesystem(fs):
    """Close resources owned by an uncached fsspec filesystem instance."""
    close = getattr(fs, "close", None)
    if callable(close):
        close()
        return

    # S3FileSystem currently has no public close() method. Keep its private
    # session cleanup details confined to this compatibility helper.
    s3_creator = getattr(fs, "_s3creator", None)
    close_session = getattr(fs, "close_session", None)
    if s3_creator is not None and callable(close_session):
        close_session(getattr(fs, "loop", None), s3_creator)


@contextmanager
def _managed_filesystem(protocol, **kwargs):
    """Yield an fsspec filesystem and reliably release its client resources."""
    fs = fsspec.filesystem(protocol, skip_instance_cache=True, **kwargs)
    try:
        yield fs
    finally:
        _close_filesystem(fs)


class LinkParser(HTMLParser):
    """
    A custom HTML parser to extract links from an HTML document.

    This class is a subclass of HTMLParser from the html.parser module. It overrides the handle_starttag method to
    extract 'href' attributes from 'a' tags, which represent links in an HTML document.

    Attributes
    ----------
    links : list
        List of links extracted from the HTML document.

    Methods
    -------
    handle_starttag(tag, attrs)
        Handle the start of an HTML tag.
    """

    def handle_starttag(self, tag, attrs):
        """
        Handle the start of an HTML tag.

        If the tag is an 'a' tag, this method extracts the 'href' attribute (if present) and adds it to the links list.

        Parameters
        ----------
        tag : str
            Name of the HTML tag.
        attrs : list of (str, str) tuples
            List of (name, value) pairs containing the attributes of the HTML tag.

        Notes
        -----
        This method is called by the HTMLParser feed method for each start tag encountered in the HTML document.
        """
        if tag == "a":
            attrs = {k: v for (k, v) in attrs}
            if "href" in attrs:
                link = attrs["href"]
                # kludge to support http://rbspice?.ftecs.com/
                if "/" in link:
                    link = link.split("/")[-1]
                try:
                    self.links.append((link))
                except AttributeError:
                    self.links = [(link)]


def check_downloaded_file(filename):
    """
    Check if a file exists and if it can be opened (for CDF and netCDF files).

    If the file exists but it is not CDF or netCDF, it returns True without trying to open the file.

    Parameters
    ----------
    filename : str
        Name of the file to check.

    Returns
    -------
    bool
        True if the file exists and can be opened, False otherwise.

    Notes
    -----
    This function specifically checks for CDF and netCDF files. If the file is of a different type,
    it simply checks for its existence without trying to open it.
    """
    result = False

    if is_fsspec_uri(filename):
        # cdflib only supports AWS URI currently
        # https://github.com/MAVENSDC/cdflib/blob/main/cdflib/cdfread.py#L77
        try:
            cdf_file = CDF(filename)
            return True
        except (ImportError, ModuleNotFoundError) as ie:
            logging.error("ERROR: " + str(ie))
            sys.exit(1)
        except Exception as e:
            logging.info("Cannot open CDF file: " + filename)
            logging.error(e)
            return result

    fpath = Path(filename)
    if fpath.is_file() and len(filename) > 3:
        if filename[-4:] == ".cdf":
            # Try to open the cdf file
            try:
                cdf_file = CDF(filename)
                result = True
            except:
                logging.info("Cannot open CDF file: " + filename)
                result = False
        elif filename[-3:] == ".nc":
            # Try to open the netCDF file
            try:
                netcdf_file = Dataset(filename)
                result = True
            except:
                logging.info("Cannot open netCDF file: " + filename)
                result = False
        else:
            # The file is not CDF or netCDF, issue a debug-level log message and return true
            logging.debug("The file is not CDF or netCDF. Filename: " + filename)
            result = True

    return result


class _RemoteFileMissing(Exception):
    """The primary server reported HTTP 404 or 410 during a cloud fallback request."""


def download_file(
    url=None,
    filename=None,
    headers={},
    username=None,
    password=None,
    verify=False,
    session=None,
    basic_auth=False,
    nbr_tries=0,
    text_only=None,
    force_download=False,
    return_text=False,
    *,
    _raise_on_missing=False,
):
    """
    Download a file and return its local path; this function is primarily meant to be called by the download function.

    Parameters
    ----------
    url : str
        Remote URL to download.
    filename : str
        Local file name.
    headers : dict
        Dictionary containing the headers to be passed to the requests get call.
    username : str, optional
        Username to be used in HTTP authentication.
    password : str, optional
        Password to be used in HTTP authentication.
    verify : bool, optional
        Flag indicating whether to verify the SSL/TLS certificate.
    session : requests.Session object, optional
        Requests session object that allows you to persist things like HTTP authentication through multiple calls.
    basic_auth : bool, optional
        Flag to indicate that the remote server uses basic authentication instead of digest authentication.
    nbr_tries : int, optional
        Counts how many times we tried to download the file. Default is 0.
    text_only : bool, optional
        If True, save the response content as utf-8 encoded text.  If False, treat as a stream of bytes. If None,
        try to infer the correct format from the filename suffix. Defaults to None.
    force_download : bool, optional
        Flag to indicate if the file should be downloaded even if a local version exists.
        This causes the local version of the file to be overwritten.
    return_text : bool, optional
        If True, return the response body as a string without creating a local file.
        Defaults to False.

    Returns
    -------
    str
        String containing the local file name.

    Notes
    -----
    Checks if the CDF or netCDF file can be opened, and if it can't, tries to download the file for a second time.

    In support of URIs passed as inputs, priority is given to streaming from a URI source
    rather than downloading the file(s). This behavior is separate from web-based urls
    that would become overloaded. The package fsspec is used to simulate a filesystem
    functionality for several URI protocols.
    """
    headers_original = headers
    session_original = session

    from pyspedas.config import CONFIG
    s3_use_anon = CONFIG["s3"]["use_anon_access"]

    # Cloud Awareness
    if is_fsspec_uri(url):
        protocol, path = url.split("://")
        with _managed_filesystem(protocol, anon=s3_use_anon) as remote_fs:
            try:
                remote_modtime = remote_fs.info(path)["LastModified"]
            except FileNotFoundError:
                logging.info(f"{url} was not found, continuing.")
                return None

            if is_fsspec_uri(filename): # two URIs given
                local_protocol, local_path = filename.split("://")
                with _managed_filesystem(local_protocol) as local_fs:

                    if local_fs.exists(filename):
                        local_modtime = local_fs.info(local_path)["LastModified"]

                        # local newer than remote
                        if local_modtime >= remote_modtime:
                            logging.info("Streaming from local URI (current): " + filename)
                            return filename

                    # priority to stream from remote URI
                    if not force_download:
                        logging.info("Streaming from remote: " + url)
                        return url

                    # save remote file to host os and push to uri referred to as "local"
                    logging.info("Retrieving newer remote file: " + url)
                    remote_fs.get(url, os.getcwd())
                    local_path = os.path.join(os.getcwd(), url[url.rfind("/")+1:])
                    local_fs.put(local_path, filename)
                    logging.info("File placed on \"local\": " + filename)
                    os.remove(local_path) # cleanup on host os

                    return filename

            # filename is not URI
            if os.path.exists(filename):
                if force_download:
                    logging.info("Retrieving remote file: " + url)
                    remote_fs.get(url, filename)
                    logging.info("File placed on \"local\": " + filename)
                    return filename
                local_modtime = datetime.datetime.fromtimestamp(os.path.getmtime(filename), datetime.timezone.utc)

                # remote newer than local
                if local_modtime < remote_modtime:
                    logging.info("Streaming from remote: " + url)
                    return url

                logging.info("File is current " + filename)
                return filename

            if not force_download:
                logging.info("Streaming from remote: " + url)
                return url

            # download from remote
            logging.info("Retrieving remote file: " + url)
            remote_fs.get(url, filename)
            logging.info("File placed on \"local\": " + filename)

            return filename

    # from this point, remote is NOT fsspec URI

    # update header from URI
    if is_fsspec_uri(filename):
        protocol, path = filename.split("://")
        with _managed_filesystem(protocol, anon=s3_use_anon) as fs:
            if fs.exists(filename) and not force_download:
                mod_tm = (fs.info(path)["LastModified"]).strftime("%a, %d %b %Y %H:%M:%S GMT")
                headers["If-Modified-Since"] = mod_tm
    else:
        # check if the file exists, and if so, set the last modification time in the header
        # this allows you to avoid re-downloading files that haven't changed
        if os.path.exists(filename) and not force_download:
            mod_tm = (
                datetime.datetime.fromtimestamp(
                    os.path.getmtime(filename), datetime.timezone.utc
                )
            ).strftime("%a, %d %b %Y %H:%M:%S GMT")
            headers["If-Modified-Since"] = mod_tm

    if session is None:
        session = configure_retry_session()



    if username is not None:
        session.auth = requests.auth.HTTPDigestAuth(username, password)

    connect_timeout_secs = 10
    read_timeout_secs = 20
    request_time = datetime.datetime.now()
    transfer_bytes = 0
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=ResourceWarning)
            if not basic_auth:
                fsrc = session.get(url,
                                   stream=True,
                                   verify=verify,
                                   headers=headers,
                                   timeout=(connect_timeout_secs, read_timeout_secs),
                                   )
            else:
                fsrc = session.get(
                    url,
                    stream=True,
                    verify=verify,
                    headers=headers,
                    auth=(username, password),
                    timeout=(connect_timeout_secs, read_timeout_secs),
                )
    except requests.exceptions.ConnectionError as e:
        logging.error("Unable to connect to URL: %s", str(e))
        return None

    # need to delete the If-Modified-Since header so it's not set in the dictionary in subsequent calls
    if headers.get("If-Modified-Since") is not None:
        del headers["If-Modified-Since"]

    # Only an explicit absence permits retrying a primary request on the cloud.
    if _raise_on_missing and fsrc.status_code in (404, 410):
        fsrc.close()
        raise _RemoteFileMissing(url)

    needs_to_download_file = False
    if fsrc.status_code == 304 and not force_download:
        # the file hasn't changed
        logging.info("File is current: " + filename)
        fsrc.close()
    elif fsrc.status_code == 404:
        # file not found
        logging.error("Remote file not found: " + url)
        fsrc.close()
        return None
    elif fsrc.status_code == 401 or fsrc.status_code == 403:
        # authentication issues
        logging.error("Unauthorized: " + url)
        fsrc.close()
        return None
    elif fsrc.status_code == 200 and return_text:
        response_text = fsrc.text
        fsrc.close()
        return response_text
    elif fsrc.status_code == 200 or (fsrc.status_code == 304 and force_download):
        # this is the main download case
        needs_to_download_file = True
        logging.info("Downloading " + url + " to " + filename)
    else:
        # all other problems
        logging.warning("Request returned HTTP status code %d", fsrc.status_code)
        logging.warning("Text: %s", fsrc.text)
        logging.warning("URL: %s", url)
        fsrc.close()
        return None

    content_saved_ok = True
    if needs_to_download_file:
        fsuffix = os.path.splitext(filename)[1]  # filename may be an fsspec URI
            
        # If no text_only value was passed, try to determine whether the file is text (and should be utf-8 encoded),
        # or binary (saved as-is) by looking at the file extension.

        if text_only is None:
            if fsuffix.lower() in ['', 'txt', 'csv', 'html', 'tab', 'log', 'rtf', 'md', 'xml', 'pdf']:
                text_only = True
            else:
                text_only = False

        temp_name = None
        try:
            try:
                with NamedTemporaryFile(delete=False, suffix=fsuffix) as ftmp:
                    temp_name = ftmp.name
                    for chunk in fsrc.iter_content(
                        chunk_size=1024 * 1024, decode_unicode=text_only
                    ):
                        if not chunk:
                            continue
                        if isinstance(chunk, str):
                            chunk = chunk.encode("utf-8")
                        transfer_bytes += ftmp.write(chunk)
            except requests.exceptions.ChunkedEncodingError:
                logging.warning("A ChunkedEncodingError was encountered while saving the request data.  The file may be corrupted.")
                content_saved_ok = False

            completion_time = datetime.datetime.now()
            elapsed_dt = completion_time - request_time
            elapsed_secs = elapsed_dt.total_seconds()
            transfer_mbytes = transfer_bytes / 1024 / 1024
            transfer_rate = transfer_mbytes/elapsed_secs
            # We may want to have more categories here, and explicitly log very slow transfers
            transfer_quality = rate_connection_quality(elapsed_secs, transfer_mbytes, transfer_rate)

            if is_fsspec_uri(filename):
                protocol, path = filename.split("://")
                with _managed_filesystem(protocol, anon=s3_use_anon) as fs:
                    # copy method is within filesystems under fsspec
                    if check_downloaded_file(temp_name):
                        fs.put(temp_name, filename)
                        logging.info(f"Download of {filename} complete, {transfer_mbytes:.3f} MB in {elapsed_secs:.1f} sec ({transfer_rate:.3f} MB/sec) ({transfer_quality})")
                    else:
                        logging.error(f"Download of {filename} failed, {transfer_mbytes:.3f} MB in {elapsed_secs:.1f} sec ({transfer_rate:.3f} MB/sec) ({transfer_quality}). The temp file will be removed.")
                        logging.error("If the same file has been already downloaded previously, it might be possible to use that instead.")
            else:
                # make sure the directory exists
                if (
                    not os.path.exists(os.path.dirname(filename))
                    and os.path.dirname(filename) != ""
                ):
                    os.makedirs(os.path.dirname(filename))

                # if the download was successful, copy to data directory
                if check_downloaded_file(temp_name):
                    copy(temp_name, filename)
                    logging.info(f"Download of {filename} complete, {transfer_mbytes:.3f} MB in {elapsed_secs:.1f} sec ({transfer_rate:.3f} MB/sec) ({transfer_quality})")
                else:
                    logging.error(f"Download of {filename} failed, {transfer_mbytes:.3f} MB in {elapsed_secs:.1f} sec ({transfer_rate:.3f} MB/sec) ({transfer_quality}). The temp file will be removed.")
                    logging.error("If the same file has been already downloaded previously, it might be possible to use that instead.")
        finally:
            fsrc.close()
            if temp_name is not None:
                try:
                    os.unlink(temp_name)
                except (FileNotFoundError, PermissionError):
                    pass
            

    # At this point, we check if the file can be opened.
    # If it cannot be opened, we delete the file and try again.

    # We haven't tried the download a second time yet, so we'll set the second_try flag to non-null
    second_try = False
    if nbr_tries == 0 and (content_saved_ok is False or check_downloaded_file(filename) is False):
        nbr_tries = 1
        logging.info("There was a problem with the file: " + filename)
        logging.info("We are going to download it for a second time.")
        if is_fsspec_uri(filename):
            with _managed_filesystem(protocol, anon=s3_use_anon) as fs:
                fs.delete(filename)
        elif os.path.exists(filename):
            os.unlink(filename)

        second_try = download_file(
            url=url,
            filename=filename,
            headers=headers_original,
            username=username,
            password=password,
            verify=verify,
            session=session_original,
            basic_auth=basic_auth,
            nbr_tries=nbr_tries,
            _raise_on_missing=_raise_on_missing,
            text_only=text_only,
        )

    # If the file again cannot be opened, we give up.
    # Since we did the second download with another call to download_file(), the content_saved_ok flag
    # is no longer valid.  If the recursive call also failed, it should have returned None, so we'll
    # check for that.
    # TODO: Maybe this block should be indented another level, and only run if we made a second attempt?
    if nbr_tries > 0 and (second_try is None or check_downloaded_file(filename) is False):
        nbr_tries = 2
        logging.info("Tried twice. There was a problem with the file: " + filename)
        logging.info("File will be removed. Try to download it again at a later time.")
        if is_fsspec_uri(filename):
            with _managed_filesystem(protocol, anon=s3_use_anon) as fs:
                fs.delete(filename)
        elif os.path.exists(filename):
            os.unlink(filename)
        filename = None

    return filename


def _user_agent():
    try:
        release_version = version("pyspedas")
    except PackageNotFoundError:
        release_version = "bleeding edge"
    return "pySPEDAS " + release_version


def download(
    remote_path="",
    remote_file: str | list[str] = "",
    local_path="",
    local_file="",
    headers={},
    username=None,
    password=None,
    verify=True,
    session=None,
    no_download=False,
    last_version=False,
    basic_auth=False,
    regex=False,
    no_wildcards=False,
    text_only=None,
    force_download=False,
    return_text=False,
    versioned_regex=None,
    *,
    cloud_download=0,
    cloud_source=None,
):
    """
    Download one or more remote files and return their local paths.

    Parameters
    ----------
    remote_path : str
        String consisting of a common URL base for all remote files.
    remote_file : str or list of str
        String or string array of URLs to remote files.
    local_path : str
        String consisting of a common local path for all local files.
    local_file : str or list of str
        String or string array of local destination file names.
    headers : dict
        Dictionary containing the headers to be passed to the requests get call.
    username : str, optional
        Username to be used in HTTP authentication.
    password : str, optional
        Password to be used in HTTP authentication.
    basic_auth : bool, optional
        Flag to indicate that the remote server uses basic authentication instead of digest authentication.
    verify : bool, optional
        Flag indicating whether to verify the SSL/TLS certificate.
    session : requests.Session object, optional
        Requests session object that allows you to persist things like HTTP authentication through multiple calls.
    no_download : bool, optional
        Flag to not download remote files.
    last_version : bool, optional
        If True, select the lexicographically last wildcard match. With
        ``versioned_regex``, select the last match per identity instead.
        Defaults to False (return all matches).
    versioned_regex : str or compiled regex, optional
        Used only with ``last_version=True``. Fully match each candidate basename
        with a named ``identity`` capture group, then select the lexicographically
        last filename per identity. An optional ``version`` group is accepted
        but does not affect sorting. The glob (or ``regex=True`` filename pattern)
        still determines the candidates. Applies to HTTP, fsspec/S3 and offline
        cache searches. Invalid regexes or unmatched candidates raise ValueError.
        Defaults to None, preserving selection of one last match overall.
    regex : bool, optional
        Flag to allow regular expressions in the file name matching, instead of unix style matching.
    no_wildcards : bool, optional
        Flag to assume no wild cards in the requested url/filename.
    text_only : bool, optional
        If True, save the response content as utf-8 encoded text.  If False, treat as a stream of bytes. If None,
        try to infer the correct format from the filename suffix.  Defaults to None.
    force_download : bool, optional
        Flag to indicate if the file should be downloaded even if a local version exists.
        This causes the local version of the file to be overwritten.
    return_text : bool, optional
        If True, return the response body as a string without creating a local file.
        This option supports a single direct URL and does not perform wildcard
        expansion. Defaults to False.
    cloud_download : {0, 1, 2}, optional
        As in IDL SPEDAS spd_download, 0 (default) uses the original source,
        1 checks the HTTP server first and tries the cloud for each missing
        file or pattern, and 2 uses only the cloud. Authentication and server
        errors do not trigger fallback. no_download still uses only the cache.
        force_download controls refresh independently of source selection.
    cloud_source : dict, optional
        Public bucket settings for modes 1 and 2, for example
        {"type": "aws", "url": "https://archive.data.noaa.gov/satellite-spaceweather/",
        "dir": "GOES-R/GOES-19/MAG/"}. Use relative remote_file paths, such as
        "magn-l2-avg1m/2026/12/dn_*_g19_d20261218_v*.nc". The same paths are
        used under local_path for either source. The primary session, credentials
        and custom headers are never passed to the bucket. In cloud modes
        local_file can rename a single result. Wildcards and regular expressions
        apply to the filename only.

    Cloud Awareness
    ---------------
    In support of URIs passed as inputs, priority is given to streaming from a URI source
    rather than downloading the file(s). This behavior is separate from web-based urls
    that would become overloaded. The package fsspec is used to simulate a filesystem
    functionality for several URI protocols.

    Returns
    -------
    list of str or str
        String list specifying the full local path to all requested files. If
        ``return_text`` is True, return the response body as a string instead.

    Examples
    --------
    >>> from pyspedas import download
    >>> remote_path = "https://spdf.gsfc.nasa.gov/pub/data/omni/omni_cdaweb/hro_5min/2012/"
    >>> remote_files = ["omni_hro_5min_20121101_v01.cdf", "omni_hro_5min_20121201_v01.cdf"]
    >>> local_path = "/tmp/omni/"
    >>> files = download(remote_path=remote_path, remote_file=remote_files, local_path=local_path)
    >>> print(files)
    ['/tmp/omni/omni_hro_5min_20121101_v01.cdf', '/tmp/omni/omni_hro_5min_20121201_v01.cdf']
    """
    from pyspedas.config import CONFIG
    s3_use_anon = CONFIG["s3"]["use_anon_access"]

    if not isinstance(cloud_download, int) or cloud_download not in (0, 1, 2):
        raise ValueError("cloud_download must be 0, 1 or 2")
    if cloud_download:
        from .download_cloud import _download_cloud

        return _download_cloud(
            cloud_download,
            cloud_source,
            remote_path,
            remote_file,
            local_path,
            local_file,
            no_download=no_download,
            last_version=last_version,
            versioned_regex=versioned_regex,
            regex=regex,
            no_wildcards=no_wildcards,
            verify=verify,
            text_only=text_only,
            force_download=force_download,
            return_text=return_text,
            session=session,
            headers=headers,
            username=username,
            password=password,
            basic_auth=basic_auth,
        )

    local_file_in = local_file

    if isinstance(remote_path, list):
        logging.error("Remote path must be a string")
        return

    if isinstance(local_path, list):
        logging.error("Local path must be a string")
        return

    if local_path == "":
        local_path = str(Path("").resolve())

    if username is not None and password is None:
        logging.error("Username provided without password")
        return

    if session is None:
        session = configure_retry_session()

    if username is not None:
        session.auth = requests.auth.HTTPDigestAuth(username, password)

    if headers.get("User-Agent") is None:
        headers["User-Agent"] = _user_agent()

    out = []
    index_table = {}

    # To avoid hammering the remote server with repeated failing requests, if we have a problem with an index
    # URL we'll add it to bad_index_set and skip it if it comes up again.
    bad_index_set = set()

    if not isinstance(remote_file, list):
        remote_file = [remote_file]

    if return_text and len(remote_file) != 1:
        logging.error("return_text=True supports only one remote file")
        return None

    urls = [remote_path + rfile for rfile in remote_file]

    for url in urls:
        resp_data = None
        url_file = url[url.rfind("/") + 1 :]
        url_base = url.replace(url_file, "")

        # automatically use remote_file locally if local_file is not specified
        if local_file_in == "":
            # if remote_file is the entire url then only use the filename
            if remote_path == "":
                local_file = url_file
            else:
                local_file = url.replace(remote_path, "")

                if local_file == "":  # remote_path was the full file name
                    local_file = remote_path[remote_path.rfind("/") + 1 :]

        filename = os.path.join(local_path, local_file)

        short_path = local_file[: 1 + local_file.rfind("/")]

        if not no_download:
            # expand the wildcards in the url
            if not return_text and ("?" in url or "*" in url or regex) and (
                not no_download and not no_wildcards
            ):
                if index_table.get(url_base) is not None and not is_fsspec_uri(url):
                    links = index_table[url_base]
                elif url_base in bad_index_set:
                    logging.info(
                        "Skipping remote index: "
                        + url_base
                        + " (previous attempt failed)"
                    )
                    continue
                elif is_fsspec_uri(url):
                    # when remote is URI, do not download data / read in place
                    protocol, path = url.split("://")
                    with _managed_filesystem(protocol, anon=s3_use_anon) as fs:
                        if not is_fsspec_uri(local_path):
                            if force_download:
                                # obtain the file names to be used in the new remote_file argument
                                # URIs are not Paths so cannot use Path.name or os.path.basename
                                links = [link[link.rfind("/")+1:] for link in fs.glob(url)]
                                index_table[url_base] = links
                            else:
                                links = [protocol + "://" + link for link in fs.glob(url)]

                                if len(links) > 0:
                                    links = sorted(links)
                                    if last_version:
                                        if versioned_regex is None:
                                            links = links[-1:]
                                        else:
                                            links = last_version_per_identity(links, versioned_regex)

                                    for link in links:
                                        logging.info("Using remote URI file: "+link)
                                        out.append(link)
                                    continue
                        else:
                            # local is URI so we are just updating files between URIs
                            if index_table.get(url_base) is None:
                                logging.info("Retrieving listings from directory: " + url_base)
                            else:
                                # reset since we glob for specific files instead of a full directory listing
                                index_table = {}
                            links = [link[link.rfind("/")+1:] for link in fs.glob(url)]
                            index_table[url_base] = links
                else:
                    logging.info("Downloading remote index: " + url_base)

                    # we'll need to parse the HTML index file for the file list
                    index_start_time = datetime.datetime.now()
                    connect_timeout_secs = 10
                    read_timeout_secs = 20
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", category=ResourceWarning)
                        try:
                            if not basic_auth:
                                html_index = session.get(
                                    url_base,
                                    verify=verify,
                                    headers=headers,
                                    timeout=(connect_timeout_secs, read_timeout_secs),
                                )
                            else:
                                html_index = session.get(
                                    url_base,
                                    verify=verify,
                                    headers=headers,
                                    auth=(username, password),
                                    timeout=(connect_timeout_secs, read_timeout_secs),
                                )
                        except requests.exceptions.ConnectionError:
                            # Add this index to bad_index_set and cool down a bit
                            logging.warning(f"Connection error getting remote index {url_base}, marking this URL as bad")
                            bad_index_set.add(url_base)
                            sleep(2)
                            continue

                    if html_index.status_code == 404:
                        logging.error("Remote index not found: " + url_base)
                        # Add this index to bad_index_set and cool down a bit
                        bad_index_set.add(url_base)
                        sleep(2)
                        continue

                    if html_index.status_code == 401 or html_index.status_code == 403:
                        logging.error("Unauthorized: " + url_base)
                        # Add this index to bad_index_set and cool down a bit
                        bad_index_set.add(url_base)
                        sleep(2)
                        continue

                    # grab the links
                    link_parser = LinkParser()
                    link_parser.feed(html_index.text)

                    try:
                        links = link_parser.links
                        index_table[url_base] = links
                    except AttributeError:
                        links = []

                    index_done_time = datetime.datetime.now()
                    index_dt = index_done_time - index_start_time
                    index_elapsed = index_dt.total_seconds()

                    if index_elapsed > 5.0:
                        logging.warning(f"Remote index took {index_elapsed:.1f} seconds to return, may indicate problems on remote server (index_slow)")
                # find the file names that match our string
                if not regex:
                    # note: fnmatch.filter accepts ? (single character) and * (multiple characters)
                    new_links = fnmatch.filter(links, url_file)
                else:
                    reg_expression = re.compile(url_file)
                    new_links = list(filter(reg_expression.match, links))

                if len(new_links) == 0:
                    logging.info(
                        "No links matching pattern %s found at remote index %s",
                        url_file,
                        url_base,
                    )

                if last_version:
                    if versioned_regex is None:
                        new_links = sorted(new_links)[-1:]
                    else:
                        new_links = last_version_per_identity(new_links, versioned_regex)

                if "?" in remote_path or "*" in remote_path:
                    # the user specified a wild card in the remote_path
                    remote_path = url_base

                # download the files
                # Add a small delay between requesting the index and requesting the files
                sleep(1)

                for new_link in new_links:
                    resp_data = download(
                        remote_path=remote_path,
                        remote_file=short_path + new_link,
                        local_path=local_path,
                        username=username,
                        password=password,
                        verify=verify,
                        headers=headers,
                        session=session,
                        basic_auth=basic_auth,
                        text_only=text_only,
                        force_download=force_download,
                        last_version=last_version,
                        versioned_regex=versioned_regex,
                    )
                    if resp_data is not None:
                        for file in resp_data:
                            out.append(file)
                session.close()
                continue
            resp_data = download_file(
                url=url,
                filename=filename,
                username=username,
                password=password,
                verify=verify,
                headers=headers,
                session=session,
                basic_auth=basic_auth,
                text_only=text_only,
                force_download=force_download,
                return_text=return_text,
            )

            if return_text:
                return resp_data

        if resp_data is not None:
            if not isinstance(resp_data, list):
                resp_data = [resp_data]
            for file in resp_data:
                out.append(file)
        else:
            # download wasn't successful, search for local files
            # logging.info("Searching for local files...")

            temp_out = []

            if local_path == "":
                local_path_to_search = str(Path(".").resolve())
            else:
                local_path_to_search = local_path

            local = local_file[local_file.rfind("/") + 1 :]

            # find matching files from URI
            if is_fsspec_uri(local_path_to_search):
                protocol, path = local_path_to_search.split("://")
                with _managed_filesystem(protocol, anon=s3_use_anon) as fs:
                    walk = list(fs.walk(local_path_to_search))
            else:
                walk = os.walk(local_path_to_search)

            for dirpath, dirnames, filenames in walk:
                if not regex:
                    matching_files = fnmatch.filter(filenames, local)
                else:
                    reg_expression = re.compile(local)
                    matching_files = list(filter(reg_expression.match, filenames))

                for file in matching_files:
                    if is_fsspec_uri(local_path_to_search):
                        temp_out.append(protocol + "://" + dirpath + '/' + file)
                        logging.info("Streaming from local URI: " + temp_out[-1])
                    else:
                        # out.append(os.path.join(dirpath, file))
                        temp_out.append(os.path.join(dirpath, file))

            # check if the file exists, and if so, set the last modification time in the header
            if len(temp_out) == 0:
                logging.info("No local files found for " + url)
                continue
            temp_out = sorted(temp_out)

            if last_version:
                if versioned_regex is None:
                    temp_out = temp_out[-1:]
                else:
                    temp_out = last_version_per_identity(temp_out, versioned_regex)
            out.extend(temp_out)
            logging.info(f"Local files found: {temp_out}")

    session.close()
    return out
