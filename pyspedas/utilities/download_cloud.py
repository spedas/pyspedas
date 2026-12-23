"""Opt-in public archive support for download(), following IDL spd_download_cloud."""

import fnmatch
import logging
import os
import re
from contextlib import ExitStack
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

import requests

from .download import LinkParser, _RemoteFileMissing, _user_agent, configure_retry_session, download, download_file
from .last_version_per_identity import last_version_per_identity

logger = logging.getLogger(__name__)


def _safe_name(name):
    """Only accept immediate children of the requested directory."""
    return name not in ("", ".", "..") and not any(c in name for c in ("/", "\\", ":", "\x00"))


def _s3_list(session, root, prefix, verify):
    """List a public S3 prefix, including all pages of ListObjectsV2."""
    params = {"list-type": "2", "delimiter": "/", "prefix": prefix}
    names = []
    tokens = set()
    while True:
        with session.get(root, params=params, verify=verify, timeout=(10, 20)) as response:
            response.raise_for_status()
            if b"<!DOCTYPE" in response.content:
                raise ValueError("Unexpected document type in S3 listing")
            page = ElementTree.fromstring(response.content)
        if page.tag.split("}")[-1] != "ListBucketResult":
            raise ValueError("Expected an S3 bucket listing")
        for entry in page.findall("{*}Contents/{*}Key"):
            key = entry.text or ""
            if key.startswith(prefix):
                name = key[len(prefix) :]
                if _safe_name(name):
                    names.append(name)
        more = page.findtext("{*}IsTruncated")
        if more == "false":
            return names
        token = page.findtext("{*}NextContinuationToken")
        if more != "true" or not token or token in tokens:
            raise ValueError("Invalid S3 pagination")
        tokens.add(token)
        params["continuation-token"] = token


def _cloud_source(source):
    """Validate a bucket endpoint separately from its object prefix."""
    if not isinstance(source, dict) or not all(isinstance(source.get(k), str) for k in ("type", "url", "dir")):
        raise ValueError("cloud_source requires string fields type, url and dir")
    if source["type"].lower() != "aws":
        raise ValueError(f"Unsupported cloud source: {source['type']}")
    url = urlsplit(source["url"])
    if url.scheme not in ("http", "https") or not url.hostname or url.username is not None or url.query or url.fragment:
        raise ValueError("cloud_source url must be an HTTP(S) bucket URL")
    prefix = source["dir"].strip("/")
    if ".." in prefix.split("/") or "\\" in prefix:
        raise ValueError("Invalid cloud_source directory")
    return source["url"].rstrip("/") + "/", prefix + "/" if prefix else ""


def _primary_list(session, url, verify, headers, auth):
    """Distinguish a missing directory from a failed request."""
    with session.get(url, verify=verify, headers=headers, auth=auth, timeout=(10, 20)) as response:
        if response.status_code in (404, 410):
            return []
        if response.status_code != 200:
            raise requests.HTTPError(f"HTTP {response.status_code} from primary index")
        parser = LinkParser()
        parser.feed(response.text)
        return [name for name in getattr(parser, "links", []) if _safe_name(name)]


def _request_parts(request, regex, no_wildcards, return_text):
    """Keep expansion in the filename, never in a directory or URL."""
    if not isinstance(request, str):
        raise TypeError("remote_file entries must be strings")
    *folders, pattern = request.split("/")
    expand = not (return_text or no_wildcards) and (regex or any(c in pattern for c in "*?["))
    # Regular expressions can contain backslash escapes. Validate actual matches
    # as filenames when reading the listing, before joining them to local_path.
    if not all(_safe_name(folder) for folder in folders) or not pattern:
        raise ValueError("Cloud downloads require relative remote_file paths")
    if not (regex and expand) and not _safe_name(pattern):
        raise ValueError("Cloud downloads require relative remote_file paths")
    return request[: -len(pattern)], pattern, expand


def _download_cloud(
    mode,
    source,
    remote_path,
    remote_file,
    local_path,
    local_file,
    *,
    no_download,
    last_version,
    versioned_regex,
    regex,
    no_wildcards,
    verify,
    text_only,
    force_download,
    return_text,
    session,
    headers,
    username,
    password,
    basic_auth,
):
    """Choose a source per request and use download_file for both transfers."""
    files = remote_file if isinstance(remote_file, list) else [remote_file]
    if return_text and len(files) != 1:
        raise ValueError("return_text=True supports only one remote file")
    if local_file and (len(files) != 1 or not isinstance(local_file, str)):
        raise ValueError("Cloud downloads support local_file only for a single destination")
    if not no_download:
        root, prefix = _cloud_source(source)
        if mode == 1:
            primary_url = urlsplit(remote_path if isinstance(remote_path, str) else "")
            if primary_url.scheme not in ("http", "https") or not primary_url.hostname:
                raise ValueError("cloud_download=1 requires an HTTP(S) remote_path")
            if username is not None and password is None:
                raise ValueError("Username provided without password")

    local_path = local_path or os.getcwd()
    indexes = {}
    out = []

    def matches(directory, pattern, cloud):
        # Only cache complete listings. None means a failure, [] a genuine miss.
        key = (cloud, directory)
        if key not in indexes:
            try:
                if cloud:
                    indexes[key] = _s3_list(bucket, root, prefix + directory, verify)
                else:
                    auth = (username, password) if basic_auth else None
                    indexes[key] = _primary_list(primary, remote_path + directory, verify, primary_headers, auth)
            except (requests.RequestException, ElementTree.ParseError, ValueError) as exc:
                logger.warning("Cannot list %s: %s", (root + prefix if cloud else remote_path) + directory, exc)
                indexes[key] = None
        names = indexes[key]
        if names is None:
            return None
        if regex:
            names = list(filter(re.compile(pattern).match, names))
        else:
            names = fnmatch.filter(names, pattern)
        if last_version:
            if versioned_regex is not None:
                return last_version_per_identity(names, versioned_regex)
            return sorted(names)[-1:]
        return names

    def fetch(relative, cloud):
        if cloud:
            url = root + quote(prefix + relative)
            options = {"session": bucket, "headers": {}}
        else:
            url = remote_path + relative
            options = {
                "session": primary,
                "headers": primary_headers.copy(),
                "username": username,
                "password": password,
                "basic_auth": basic_auth,
                "_raise_on_missing": True,
            }
        try:
            return download_file(
                url=url,
                filename=os.path.join(local_path, local_file or relative),
                verify=verify,
                text_only=text_only,
                force_download=force_download or return_text,
                return_text=return_text,
                **options,
            )
        except requests.RequestException as exc:
            logger.warning("Cannot download %s: %s", url, exc)
            return None

    def cached(relative):
        # Reuse download's offline matching, including version grouping and URI caches.
        subdir, _, pattern = (local_file or relative).rpartition("/")
        return download(
            local_path=os.path.join(local_path, subdir),
            remote_file=pattern,
            no_download=True,
            regex=regex,
            last_version=last_version,
            versioned_regex=versioned_regex,
        )

    with ExitStack() as stack:
        if not no_download:
            # Keep the caller's credentials, cookies and custom headers on the primary.
            bucket = stack.enter_context(configure_retry_session())
            bucket.headers["User-Agent"] = _user_agent()
            if mode == 1:
                primary = session if session is not None else stack.enter_context(configure_retry_session())
                primary_headers = dict(headers)
                primary_headers.setdefault("User-Agent", _user_agent())
                if username is not None and not basic_auth:
                    primary.auth = requests.auth.HTTPDigestAuth(username, password)

        for request in files:
            directory, pattern, expand = _request_parts(request, regex, no_wildcards, return_text)
            if no_download:
                out.extend(cached(request))
                continue

            cloud = mode == 2
            names = matches(directory, pattern, cloud) if expand else [pattern]
            if not cloud and names == []:
                cloud = True
                names = matches(directory, pattern, cloud)
            if not names:
                out.extend(cached(request))
                continue

            if local_file and len(names) > 1:
                raise ValueError("Multiple matches cannot share a single local_file")
            single_version = expand and last_version and versioned_regex is None
            for name in names:
                relative = directory + name
                try:
                    result = fetch(relative, cloud)
                except _RemoteFileMissing:
                    # A stale HTML index can point to an obsolete version.
                    if single_version:
                        replacements = matches(directory, pattern, True)
                        if not replacements:
                            out.extend(cached(request))
                            continue
                        relative = directory + replacements[0]
                    result = fetch(relative, True)
                if return_text:
                    return result
                if result is None:
                    out.extend(cached(request if single_version else relative))
                else:
                    out.append(result)
    return out
