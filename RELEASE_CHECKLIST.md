# Release checklist

For each StarkLLM desktop release (`X.Y.Z`). The rules behind it are in [docs/RULES.md](docs/RULES.md).
Each release gets an issue from the **Release** template (`.github/ISSUE_TEMPLATE/release.md`, made from this file
by `python3 scripts/release/release_issue.py --write` after every change here); the tag comes after its last box.

Every item is done for a version before it is published, and before work on the next version is called finished.
Nothing stays open for a version that is already out (owner, 12 Dec 2026). An item may be skipped only with the
owner's explicit OK, written into the release pull request.

## Test builds

A build for testing before the release is named `X.Y.Z-beta.N`: `2.8.1-beta.1`, then `2.8.1-beta.2`, and so on (set
with `python3 scripts/release/versions.py --set X.Y.Z-beta.N`, on a `test/` branch). Not `-rcN`: a `2.8.0-rc4`
build could not update itself to 2.8.0 (8 Dec 2026). `npm run dist` and `npm run dist:test` stop on any other label
(`desktop/build/check-version.js`). In SemVer `2.8.1` is newer than every `2.8.1-beta.N`, so a PC with a test build is
offered the final release in the app.

## Before

- [ ] Every pull request in the release is merged with **Checks** green.
- [ ] Answer changes (class A) since the last release: the scenario numbers in their pull requests show no regression.
- [ ] Risky changes (class R): Windows workflows green; fresh install and update from the last release tested on a
      real Windows PC.
- [ ] `RELEASE_NOTES.md`: what changed for users, in plain words.
- [ ] Dependencies changed: `THIRD-PARTY.md` written again (`scripts/third-party.py`).
- [ ] `piper-tts` changed: versions, commits and hashes in `NOTICE` and `docs/source-offer.md` follow it
      (`backend/tests/test_source_offer.py`).
- [ ] Version set with `python3 scripts/release/versions.py --set X.Y.Z` (source `desktop/package.json`; it also writes
      `desktop/package-lock.json`, `backend/app/core/config.py` and `frontend/package.json`; CI fails on a mismatch).
- [ ] `RELEASE_NOTES.md` has a section for **every** published version up to this one (none missing).
- [ ] `README.md` is current: it says no version number (title, package names `StarkLLM-v<version>-...` and links point
      to the latest release; `versions.py` fails when it names another version), and its requirements, install steps,
      languages and features still match this release (including the Mac).
- [ ] CI is fully green on the release commit: every workflow, including the Windows backend tests. A job that was
      cancelled without a runner is run again until it passes, or the reason is written down.

## Full test (everything green)

- [ ] The beta build (`X.Y.Z-beta.N`) is signed like the release.
- [ ] Fresh install and in-app update from the previous public version on a real Windows PC: data, settings, chats,
      backup, signature and the first engine start.
- [ ] **No publishing while this is open:** the update ran *inside the app* from the previous public version (offer,
      download, install, data kept), on a PC with and one without Microsoft's C++ runtime. Workflow "In-app update from
      the public version" with `before-publishing` on: it takes the signed files of the draft release. Running the
      installer by hand does not count.
- [ ] Answer quality run on a second PC (main languages): no empty answers, no leaked reasoning, no regression.
- [ ] Each changed feature checked on a real setup (for example n8n, phone pairing, tablet).
- [ ] A short check of the interface in all ten languages; screenshots per language when the interface changed.
- [ ] Every finding is fixed, or moved to the next version with the owner's OK.

## Texts and website

- [ ] Short release notes in plain English, translated into the nine other languages and read by a second reviewer.
- [ ] In-app help and the manual cover the new features.
- [ ] Website pull request into `design/modern-home`, covering:
  - the changelog with every version up to this one, translated;
  - the features, manual, help and Lucy FAQ pages in ten languages.
- [ ] The website pull request builds, `check_links` reports 0 broken links, and `check_i18n` passes.
- [ ] The website pull request has a preview link that shows the site as it will look with the new version.

## Owner

- [ ] A PDF for the owner, covering:
  - everything that will be published: version, changes, notes in all languages and screenshots;
  - the new website texts;
  - the website preview link.
- [ ] The owner's short OK to publish.

## Release

- [ ] The release pull request is approved and merged (R1); the tag points at its merge commit.
- [ ] Assets come from the Windows workflow of that commit: installer, `latest.yml`, blockmap; checksums in the
      README.
- [ ] The release text is generated, not written by hand:
      `python3 scripts/release/release_notes.py title X.Y.Z` and `... body X.Y.Z` (`gh release create --notes-file`).
- [ ] Engine images for the version are on GHCR (`engine-images` workflow) and can be pulled.
- [ ] Website shows the new version (built from the latest release).
- [ ] The SBOM workflow attached `sbom-desktop`, `sbom-frontend` and `sbom-engine` to the release.

## After

- [ ] In-app update from the previous release on a real Windows PC: update found, downloaded, installed, engine
      updated, documents and chats still there. Run the workflow "In-app update from the public version" as well.
- [ ] Fresh install on a PC without StarkLLM: start, add a letter, ask a question, get an answer with a source.
- [ ] *Windows trust* report: which files Smart App Control would block (R6). After the certificate: none.
- [ ] Rules review: go through docs/RULES.md. Did a rule slow work down without preventing anything? Change or
      remove it, and record that.
