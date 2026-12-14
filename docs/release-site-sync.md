# Release → website: design note (issue #556, roadmap Q1)

Status: **design only**. Nothing here is built yet, and no workflow touches the website. The owner decides on the
open questions at the end first.

## Why

The 2.8.0 download pages showed a SHA-256 of zeros. The site deploy was a manual step after the app release, and a
hand-written `release.json` from a preview was able to reach the live site. Today:

- `starkllm-website` already refuses wrong numbers at build time. `tools/fetch_release.mjs` takes version, date, URL,
  size and SHA-256 only from `releases/latest` of this repo, and `tools/check_release.mjs` stops the build on a
  placeholder, on all zeros, on a mismatch with the release asset or on a `SITE_VERSION` mismatch.
- What is missing: (1) the deploy does not start by itself when the app is published, (2) nothing checks the pages
  after the deploy, (3) nothing checks that the changelog has the new version in all ten languages.

## Flow

```
StarkLLM: release v2.8.2 published (by the owner)
  └─ workflow release-published.yml (on: release, types [published]; final versions only, no pre-releases)
       └─ repository_dispatch "app-release" {version} → starkllm-website
starkllm-website: workflow deploy.yml (on: repository_dispatch app-release, workflow_dispatch)
  1. build      SITE_VERSION=<version> npm run build        (fetch_release + check_release: no placeholders)
  2. checks     check-links, check-i18n, check-bidi, check_changelog (new, below)
  3. deploy     environment "production" (owner as required reviewer) → push dist/ to gh-pages
  4. verify     download-page check (below) against the deployed pages
  Cloudflare purge: stays with the owner; after the purge the owner starts "verify" once more by hand
```

## Parts

1. **Trigger (this repo).** A small workflow on `release: published` that skips pre-releases and drafts and sends
   `repository_dispatch` to `StarkChristian/starkllm-website` with `{"version": "2.8.2"}`. It needs one secret,
   `WEBSITE_DISPATCH_TOKEN`: a fine-grained token limited to `starkllm-website` with *Contents: read and write*. The
   owner creates it; the token never leaves GitHub's secret store.
   Fallback without a token: the website workflow runs every hour on a schedule, compares `releases/latest` with
   the version on the live site, and deploys when they differ. This is slower (up to one hour) but needs no secret.
2. **Build and deploy (website repo).** `deploy.yml` builds the branch that is live today (`design/modern-home`,
   later `main`) with `SITE_VERSION` set to the version in the payload. Version, SHA-256 and size come only from the
   GitHub release API (`fetch_release.mjs`); a placeholder, all zeros or a mismatch stops the build
   (`check_release.mjs`). The deploy job runs in a GitHub *environment* `production` that needs the owner's approval,
   so publishing still has the owner's short OK. It needs `contents: write` on the website repo only.
3. **Changelog in ten languages (the website half of #555).** A new `tools/check_changelog.mjs` fails the build when
   `src/i18n/langs/<lang>/changelog.ts` (ar de en es fa fr it ja tr zh) has no entry for the version being deployed,
   or when an entry is still English in a non-English file (same idea as `check_language_mix.py`).
4. **Download-page check (after every deploy).** For each of the ten languages it loads the download page and checks:
   - the version equals `releases/latest`;
   - the SHA-256 shown equals the asset `digest`: 64 hex characters, not all zeros;
   - the size and date shown match the release;
   - the download link is the asset's `browser_download_url`, and a `HEAD` request on it returns 200.
   It runs against the GitHub Pages origin right after the deploy. After the owner's Cloudflare purge, a second run
   checks `https://www.starkllm.com`. A failure opens an issue in this repo labelled `release`.
5. **Release issue (#558).** The checklist box "Website shows the new version" is ticked when the verify job is
   green; the release issue links the run.

## What stays manual

- Publishing the app release (owner).
- Approving the production deploy (owner, one click in the environment).
- The Cloudflare purge (owner).

## Open questions for the owner

1. Trigger: a dispatch token (`WEBSITE_DISPATCH_TOKEN`, immediate) or the hourly schedule (no token, up to one hour)?
2. Deploy approval: a required reviewer on the `production` environment, or deploy without a click because the
   release itself was the OK?
3. Which branch is the live source of the site: `design/modern-home` or `main` of `starkllm-website`?
4. A workflow file in `starkllm-website` needs a push with the `workflow` scope. Who does it: the owner, or a token
   for the agent?
