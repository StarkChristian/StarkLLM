# Release → website (issue #556, roadmap Q1)

Status: **built on the StarkLLM side; the website side waits for the owner's steps** in
[docs/site-workflow/OWNER-STEPS.md](site-workflow/OWNER-STEPS.md). Owner decisions of 15 Dec 2026 are below.

## Why

The 2.8.0 download pages showed a SHA-256 of zeros. The site deploy was a manual step after the app release, and a
hand-written `release.json` from a preview was able to reach the live site. Before this change:

- `starkllm-website` already refused wrong numbers at build time. `tools/fetch_release.mjs` takes version, date, URL,
  size and SHA-256 only from `releases/latest` of this repo, and `tools/check_release.mjs` stops the build on a
  placeholder, on all zeros, on a mismatch with the release asset or on a `SITE_VERSION` mismatch.
- Missing: (1) the deploy did not start by itself when the app was published, (2) nothing checked the pages after the
  deploy, (3) nothing checked that the changelog has the new version in all ten languages.

## Owner decisions (15 Dec 2026)

1. **Trigger:** `repository_dispatch` from this repository to `StarkChristian/starkllm-website`, with a narrow
   fine-grained token that the owner creates (secret `SITE_DISPATCH_TOKEN` in this repository; only the repository
   `starkllm-website`, permission *Contents: Read and write*). Agents never create or handle the token.
2. **Approval:** the deploy waits for the owner's click: environment `production` in the website repository with the
   owner as required reviewer.
3. **Branch:** the live source is `design/modern-home`; it becomes the website's `main` (fast-forward, then `main`
   becomes the default branch). Steps in OWNER-STEPS.md, done by the owner; agents change no branches or settings
   in the website repository.
4. **Workflow file:** the owner pushes it to the website repository himself. It is kept here as
   [docs/site-workflow/release-site.yml](site-workflow/release-site.yml).

## Flow

```
StarkLLM: release v2.8.2 published (by the owner)
  └─ .github/workflows/release-published.yml (final releases only; no secret → a notice, nothing else)
       └─ repository_dispatch "app-release" {version} → starkllm-website
starkllm-website: .github/workflows/release-site.yml (repository_dispatch app-release, or Run workflow by hand)
  1. build    branch main, SITE_VERSION=<version> npm run build (fetch_release + check_release: release API only,
              no placeholders, no zeros); check-links, check-i18n, check-bidi; check_site.mjs --dist dist
  2. deploy   environment "production" (owner approves) → dist/ replaces gh-pages (GitHub Pages, www.starkllm.com)
  3. verify   check_site.mjs --base https://www.starkllm.com, retried for up to 15 minutes
Cloudflare purge: the owner; afterwards StarkLLM's workflow "Website check" (site-check.yml) checks the live site again
```

`repository_dispatch` runs the workflow file of the default branch. The website's default branch is `gh-pages` today,
which every deploy replaces, so the workflow can only work after `main` is the default branch (OWNER-STEPS.md, step 1).

## Parts

1. **Trigger (this repository):** `.github/workflows/release-published.yml`. On `release: published` it skips drafts
   and pre-releases, checks the version format and sends `{"event_type": "app-release", "client_payload":
   {"version": "2.8.2"}}` to the website. Without `SITE_DISPATCH_TOKEN` it ends green with a notice. Run by hand it
   sends the event again for a given version.
2. **Build and deploy (website repository):** `docs/site-workflow/release-site.yml`. The build fails unless the
   version in the event is the latest published release (`SITE_VERSION`, `check_release.mjs`). The deploy job runs
   only after the owner's approval and has `contents: write` on the website repository only (its own
   `GITHUB_TOKEN`); it keeps `CNAME` and `.nojekyll` from the build.
3. **Ten-language check:** `scripts/release/check_site.mjs` (tests: `scripts/release/test_check_site.mjs`, run in
   `checks.yml`). Numbers only from the GitHub release API. For each language of the site (ten; eleven from 2.9.0,
   when Portuguese came: `SINCE` in the script):
   - download page: the version and installer name; the SHA-256 equals the asset `digest` (64 hex characters, not all
     zeros) and no other SHA-256 is shown; the size in bytes (any digit set and grouping); the publish date written as
     the site writes it; the installer link is the asset's `browser_download_url`, and that URL answers 200;
   - changelog: an entry for the version, marked as the latest, and outside English a translated entry (not the
     English notes with `lang="en"`). This is the changelog-in-ten-languages check of #555.
   It runs on the build before the deploy (`--dist`), on the live site after the deploy (`--base`, cache-busting
   query, `--wait`), and by hand from `site-check.yml`. Checked against the live site with 2.8.1: all ten languages
   pass; with 2.8.0 every language fails, as it should.
4. **Release issue (#558):** the checklist box "Website shows the new version" is ticked when the verify job is
   green; the release issue links the run.

## What stays manual

- Publishing the app release (owner).
- Approving the production deploy (owner, one click).
- The Cloudflare purge (owner), then "Website check" by hand.
- Renewing `SITE_DISPATCH_TOKEN` before it expires (owner).
