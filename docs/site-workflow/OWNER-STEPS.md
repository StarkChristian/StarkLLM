# Website deploy after a release: what the owner does once

Design: [docs/release-site-sync.md](../release-site-sync.md) (#556). These steps are done by the owner only: they
need the owner's login, a token, a push of a workflow file or a change of repository settings. Do them in this order.

## 1. The website's `main` becomes the live source

Today the website repository `StarkChristian/starkllm-website` has the default branch `gh-pages` (the built site),
and the source of the live site is `design/modern-home`. `main` is an older state: `design/modern-home` is 229 commits
ahead of `main` and `main` has nothing of its own (checked 15 Dec 2026), so `main` can simply be moved forward.

1. Move `main` forward to `design/modern-home` (a fast-forward, nothing is lost). In a clone of the website:
   ```bash
   git fetch origin
   git push origin origin/design/modern-home:main
   ```
   If git refuses ("non-fast-forward"), someone pushed to `main` in the meantime: stop and tell Geek.
2. GitHub, `starkllm-website` → Settings → General → Default branch → switch to `main` → Update.
   Pages stays as it is (Settings → Pages: branch `gh-pages`, folder `/`, domain `www.starkllm.com`). Only the
   default branch changes: a workflow started by `repository_dispatch` runs from the default branch, and `gh-pages`
   is replaced by every deploy, so the workflow cannot live there.
3. From now on, site work goes to branches from `main` and is merged into `main`. `design/modern-home` is kept
   until the first automatic deploy has worked, then it can be deleted.

## 2. The workflow file in the website repository

Copy [release-site.yml](release-site.yml) to `.github/workflows/release-site.yml` on `main` of `starkllm-website`
and push (a push of a workflow file needs your own login or a token with the `workflow` scope):

```bash
mkdir -p .github/workflows
cp <StarkLLM>/docs/site-workflow/release-site.yml .github/workflows/release-site.yml
git add .github/workflows/release-site.yml
git commit -m "Release site workflow: build, approve, deploy, check"
git push origin main
```

## 3. The `production` environment with your approval

`starkllm-website` → Settings → Environments → New environment → name `production` → Configure:

- Required reviewers: tick it, add `StarkChristian`. Leave "Prevent self-review" off (you start and approve).
- Deployment branches and tags: "Selected branches and tags" → add `main`.
- No secrets are needed in the environment.

## 4. The token that starts the website deploy

GitHub → your picture → Settings → Developer settings → Personal access tokens → Fine-grained tokens →
Generate new token:

- Token name: `StarkLLM site dispatch`
- Expiration: up to one year (note the date: the deploy stops starting by itself when it expires)
- Resource owner: `StarkChristian`
- Repository access: **Only select repositories** → `starkllm-website` (only this one)
- Repository permissions: **Contents: Read and write**. Nothing else (Metadata: Read-only is added by GitHub).

Copy the token, then in `StarkChristian/StarkLLM` → Settings → Secrets and variables → Actions → New repository
secret: name `SITE_DISPATCH_TOKEN`, value the token. Do not paste the token anywhere else.

Without this secret nothing breaks: StarkLLM's workflow "Release published: start the website deploy" says that the
secret is missing, and the site is deployed by hand (step 5, second way).

## 5. Each release from then on

1. Publish the release in StarkLLM as before (final release, not a pre-release).
2. StarkLLM's workflow "Release published" starts the website workflow by itself. By hand instead:
   `starkllm-website` → Actions → "Release site" → Run workflow → version `2.8.2`.
3. The build and the checks run (about 5 minutes). GitHub then sends you a mail "Review pending deployments":
   Actions → the run → Review deployments → tick `production` → Approve and deploy.
4. The job "verify" checks the live site in all ten languages (download page: version, SHA-256, size, date, link;
   changelog entry translated). Red means: something on the live site is wrong, the run says what and where.
5. Purge the Cloudflare cache as before. Then StarkLLM → Actions → "Website check" → Run workflow (version empty =
   the latest release) to check the live site once more.

If the build stops with "SITE_VERSION is 2.8.2, but the release is ...", the release is not published yet or is a
pre-release. If the check says "entry 2.8.2 is the English notes, not translated", the changelog translations of
that version are not on `main` of the website yet: add them, then run the workflow by hand.
