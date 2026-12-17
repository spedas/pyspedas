SPEDAS/PySPEDAS administrators guide
====================================

Build and release process
--------------------------

Overview
^^^^^^^^^

There are several resources that need to be accessed and managed for PySPEDAS releases.

* **GitHub**:  Development, testing, and release building occur on Github, and make heavy
  use of GitHub Actions.   Any developer with push access to the GitHub repository can
  trigger PySPEDAS builds, tests, and other actions.

* **PyPI**:  PySPEDAS release wheels are build and uploaded to PyPI via GitHub Actions. It
  may, on occasion, be necessary to log into PyPI itself to perform certain
  maintenance and configuration tasks, for example, managing PyPI API keys used by
  the GitHub Actions workflows.  Credentials for the PySPEDAS maintainer account on
  PyPI are granted to team members on an as-needed basis.

* **readthedocs.io**: Pushes to the PySPEDAS repository automatically trigger new uploads  and builds of our documentation at pyspedas.readthedocs.io.  Some configuration and   maintenance tasks require access via an account on readthedocs.io; credentials are    granted to team members on an as-needed basis.

* **Zenodo**: We create a Zenodo record and DOI for each PySPEDAS release.  Zenodo record  creation and release zip file uploads are performed by manually triggered GitHub
  actions.  Metadata edits and final publication are performed by logging into Zenodo
  directly.  Credentials are provided to team members on an as-needed basis. The
  Zenodo production token is stored as the ``ZENODO_API_KEY`` Actions secret.  For
  sandbox testing, also configure ``ZENODO_SANDBOX_API_KEY`` and supply the
  sandbox concept record ID when dispatching ``zenodo_draft``.  The older secret
  names ``ZENODO_API_TOKEN`` and ``ZENODO_SANDBOX_API_TOKEN`` are accepted as
  fallbacks. Both Zenodo workflows use ``pyspedas.utilities.zenodo_draft.ZenodoDraftClient`` rather than an external Zenodo action.  The client retries
  read-only requests during
  transient service failures, but never automatically retries writes whose result
  may be ambiguous.  It deliberately provides no record-publication operation;
  publication remains a manual QA decision.

Keeping documentation versioned
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The version in ``[project].version`` in ``pyproject.toml`` also supplies the
``|release|`` string displayed in the documentation. Keep a prerelease version
on ``master`` between releases so that development documentation is clearly
distinguished from documentation built from a final release tag. Use the
``pdm-bump`` plugin to manage this version.

How to release a new PySPEDAS version
---------------------------------------

Release preparation uses the following steps, including two Zenodo workflows:

#. Create a new branch named after the new version string.  We'll call this the "release branch".

#. On the release branch, finalize the version before reserving the DOI. If the
   anticipated release is already represented by a prerelease version, run:

   .. code-block:: bash

      pdm bump no-pre-release

   For example, this changes ``2.3.1a1`` to ``2.3.1`` without incrementing the
   micro number again. If starting from a final version instead, use the
   appropriate bump command (for example, ``pdm bump micro`` changes ``2.3.0``
   to ``2.3.1``). Check and commit the version change.

#. Open the PySPEDAS repository's
   `Releases page <https://github.com/spedas/pyspedas/releases>`_ and click
   **Draft a new release**. In **Choose a tag**, enter the final version with a
   leading ``v`` and choose to create a new tag on publication. Follow the
   naming convention of recent releases: for version ``2.3.1``, use tag
   ``v2.3.1`` and release title **PySPEDAS v2.3.1**. Initially select the release
   branch as the **Target** while preparing the release.

   Select the previous published release in **Previous tag**, then click
   **Generate release notes**. Treat the generated notes as a starting point:
   combine related PRs into single bullet points, retain links to the relevant
   PRs, and expand terse descriptions so readers can understand the new
   features and bug fixes. Include applicable usage changes and deprecations.
   Click **Save draft** to keep the release unpublished while testing and
   preparation continue.

#. Run ``zenodo_draft`` manually on the release branch.  It creates or reuses a
   draft in the configured concept, reserves a version DOI, updates
   ``project.urls.Versioned_DOI`` in ``pyproject.toml``, and commits the change.
#. Complete testing and resolve CI failures. Proceed when CI completes with
   no failures other than well-understood download failures caused by external
   data services; investigate those failures to confirm they do not indicate a
   code regression. Merge the approved release branch into ``master`` and
   publish to PyPI using the release workflow.
#. Return to the draft GitHub release and edit its release notes to include any
   additional work done to pass CI. Check that the notes cover all changes
   since the previous release and preserve any manual edits if regenerating
   the notes.

   Change **Target** to ``master`` after the release branch has been merged,
   and verify that the commit to be tagged contains the final version and
   reserved Zenodo DOI and matches the source published to PyPI. Confirm the
   tag and title, leave **This is a pre-release** unchecked for a final release,
   then click **Publish release**. GitHub creates the selected tag when the
   release is published. Complete this step before running ``zenodo_upload``,
   which retrieves the source archive from the published GitHub release.
#. After publishing the GitHub release, run ``zenodo_upload`` manually and
   provide its release tag.  It verifies that the DOI in the tagged source
   matches the open draft, replaces the draft payload with GitHub's tagged
   source zip, and leaves the record unpublished.  Once the production workflow
   has been validated, this manual trigger can be replaced with a
   ``release: types: [published]`` trigger.
#. Inspect and update the metadata and files on Zenodo, then publish the record
   manually.  This final step is the irreversible QA gate.
#. The version in ``[project].version`` in ``pyproject.toml`` also supplies
   the ``|release|`` string displayed in the documentation. Keep a prerelease version
   on ``master`` between releases so that development documentation is clearly
   distinguished from documentation built from a final release tag. Use the
   ``pdm-bump`` plugin to manage this version. After completing the release, start a
   fresh branch from updated ``master`` to set the next development version.
   For an anticipated micro release, run:

   .. code-block:: bash

      pdm bump pre-release --pre alpha

   For example, this changes ``2.3.1`` to ``2.3.2a1``. The command already
   increments the micro number; do not run ``pdm bump micro`` first. Commit the
   change and submit a pull request so that ``master`` and its ``latest``
   documentation display the prerelease version. Leave the completed release
   tag pointing to the final-version commit. When preparing the next release,
   use ``pdm bump no-pre-release`` as described above. If the planned release
   changes to a minor or major release, adjust the intended version before
   finalizing it.

#. Run ``pdm lock`` to regenerate the lock file.  Commit the updated ``pyproject.toml``
   and ``pdm.lock`` files, push to GitHub, then merge these updates to master.  The
   repository is now ready for the next phase of development.

DOI management
--------------

The concept DOI (all versions) is |concept_doi|.  The DOI for this version is
|versioned_doi|.  Both values come from ``[project.urls]`` in
``pyproject.toml``; do not maintain duplicate DOI constants.

At runtime, ``pyspedas.get_doi()`` returns the versioned DOI and
``pyspedas.get_doi("concept")`` returns the concept DOI.  It reads installed
package metadata from a wheel, or ``pyproject.toml`` when run in a Git checkout.

