---
name: Release
about: One issue per desktop release X.Y.Z; tick every box before the tag is made
title: "Release X.Y.Z"
---

<!-- Made from RELEASE_CHECKLIST.md by scripts/release/release_issue.py; change the checklist, then run
     python3 scripts/release/release_issue.py --write. The CI check (architecture job) fails when the two differ. -->

Version: **X.Y.Z**
Release pull request: #
Owner's OK to publish: (link to the comment)

An item may be skipped only with the owner's explicit OK, written into the release pull request and linked here.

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

## Tag

- [ ] Every box above is ticked, or its skip has the owner's OK linked here.
- [ ] Only now: the tag `vX.Y.Z` on the merge commit of the release pull request.
