SPEDAS/PySPEDAS administrators guide
====================================

Build and release process
--------------------------

The version in ``[project].version`` in ``pyproject.toml`` also supplies the
``|release|`` string displayed in the documentation. Keep a prerelease version
on ``master`` between releases so that development documentation is clearly
distinguished from documentation built from a final release tag. Use the
``pdm-bump`` plugin to manage this version.

Release preparation uses the following steps, including two Zenodo workflows:

#. On the release branch, finalize the version before reserving the DOI. If the
   anticipated release is already represented by a prerelease version, run:

   .. code-block:: bash

      pdm bump no-pre-release

   For example, this changes ``2.3.1a1`` to ``2.3.1`` without incrementing the
   micro number again. If starting from a final version instead, use the
   appropriate bump command (for example, ``pdm bump micro`` changes ``2.3.0``
   to ``2.3.1``). Check and commit the version change.

#. Run ``zenodo_draft`` manually on the release branch.  It creates or reuses a
   draft in the configured concept, reserves a version DOI, updates
   ``project.urls.Versioned_DOI`` in ``pyproject.toml``, and commits the change.
#. Complete testing, merge the branch, publish to PyPI, and publish the GitHub
   release in the usual way.
#. After publishing the GitHub release, run ``zenodo_upload`` manually and
   provide its release tag.  It verifies that the DOI in the tagged source
   matches the open draft, replaces the draft payload with GitHub's tagged
   source zip, and leaves the record unpublished.  Once the production workflow
   has been validated, this manual trigger can be replaced with a
   ``release: types: [published]`` trigger.
#. Inspect and update the metadata and files on Zenodo, then publish the record
   manually.  This final step is the irreversible QA gate.
#. After completing the release, start a fresh branch from updated ``master``
   to set the next development version. For an anticipated micro release, run:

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

The production token is stored as the ``ZENODO_API_KEY`` Actions secret.  For
sandbox testing, also configure ``ZENODO_SANDBOX_API_KEY`` and supply the
sandbox concept record ID when dispatching ``zenodo_draft``.  The older secret
names ``ZENODO_API_TOKEN`` and ``ZENODO_SANDBOX_API_TOKEN`` are accepted as
fallbacks.

Both workflows use ``pyspedas.utilities.zenodo_draft.ZenodoDraftClient`` rather
than an external Zenodo action.  The client retries read-only requests during
transient service failures, but never automatically retries writes whose result
may be ambiguous.  It deliberately provides no record-publication operation;
publication remains a manual QA decision.

DOI management
--------------

The concept DOI (all versions) is |concept_doi|.  The DOI for this version is
|versioned_doi|.  Both values come from ``[project.urls]`` in
``pyproject.toml``; do not maintain duplicate DOI constants.

At runtime, ``pyspedas.get_doi()`` returns the versioned DOI and
``pyspedas.get_doi("concept")`` returns the concept DOI.  It reads installed
package metadata from a wheel, or ``pyproject.toml`` when run in a Git checkout.

