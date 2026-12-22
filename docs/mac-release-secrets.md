# Mac release: the secrets the owner creates

The Mac app for users is signed with a **Developer ID Application** certificate and **notarized** by Apple
(`desktop/build/mac/release-config.js`, `.github/workflows/desktop-release-mac.yml`). Both switch on by themselves
once the six secrets below are in GitHub. Until then the workflow builds nothing and only lists the missing names. It
starts by hand (Actions → "Desktop release (macOS, Developer ID + notarization)" → Run workflow) and publishes nothing:
the dmg and the zip are a CI artifact.

Only the account holder can do steps 1 to 3 (Apple's rules). Claude never types passwords or handles the files; the
owner puts the secrets into GitHub himself.

## 0. Before

- An active Apple Developer Program membership (individual), with the Apple Developer agreements accepted.

## 1. The Developer ID Application certificate

1. On the Mac: Keychain Access → Certificate Assistant → "Request a Certificate From a Certificate Authority…".
   Enter your email and name, choose "Saved to disk". This makes a `.certSigningRequest` file; its private key stays
   in your login keychain.
2. developer.apple.com → Account → Certificates, Identifiers & Profiles → Certificates → "+" →
   **Developer ID Application** → Profile type **G2 Sub-CA** → upload the request → download `developerID_application.cer`.
3. Double-click the `.cer` file. Keychain Access shows "Developer ID Application: <your name> (<TEAMID>)" with its
   private key under it.
4. Right-click it → Export → format "Personal Information Exchange (.p12)" → a strong password (keep it in a password
   manager).
5. Make the base64 text for GitHub: `base64 -i Certificates.p12 | pbcopy`

Alternatively Xcode → Settings → Apple Accounts → your team → Manage Certificates → "+" → Developer ID Application
makes steps 1 to 3 in one go.

## 2. The App Store Connect API key (for notarytool)

1. appstoreconnect.apple.com → Users and Access → Integrations → **Team Keys** (the first time: "Request Access",
   then accept).
2. "+" → a name (e.g. "StarkLLM notarization") → Access **Developer** → Generate.
3. Download the `AuthKey_<KEYID>.p8` file (**possible only once**) and note the **Key ID** and the **Issuer ID** shown
   above the list.

The key can be revoked on its own at any time, without touching the certificate or the account password.

## 3. The Team ID

developer.apple.com → Account → Membership details → **Team ID** (10 letters and digits). It is also in brackets in
the certificate's name.

## 4. The secrets in GitHub

The short way: put the `.p12` and the `AuthKey_<KEYID>.p8` into a folder of their own and let the script set all six
(`--check` only looks at the files). It asks for the `.p12` password and the Issuer ID, checks that the certificate is a
Developer ID Application one, takes the Team ID from it, and prints no secret. The owner starts it himself:

    mkdir -m 700 ~/starkllm-release
    packaging/macos/set-release-secrets.sh ~/starkllm-release

By hand it is:

github.com/StarkChristian/StarkLLM → Settings → Secrets and variables → Actions → New repository secret:

| Secret | Content |
|---|---|
| `MAC_CSC_LINK` | the base64 text of the `.p12` file (step 1.5) |
| `MAC_CSC_KEY_PASSWORD` | the `.p12` password |
| `APPLE_API_KEY` | the whole text of the `.p8` file, including the BEGIN and END lines |
| `APPLE_API_KEY_ID` | the Key ID |
| `APPLE_API_ISSUER` | the Issuer ID |
| `APPLE_TEAM_ID` | the Team ID |

Afterwards delete the exported `.p12` and the `.p8` from the Downloads folder (the certificate stays in the keychain;
the `.p8` cannot be downloaded again, so keep one copy in a password manager if you want to).

## What the workflow then does

1. Builds the engine package and the app (`npm run dist:mac`).
2. Signs every program file inside-out with the hardened runtime and Apple's timestamp (`build/mac/sign.js`), then the
   dmg.
3. Sends the app, and then the dmg, to Apple's notary service (notarytool with the API key) and staples the tickets.
4. Checks it as a user's Mac will: `build/check-signed-mac.js --team <TEAMID> --notarized`, `stapler validate`,
   `spctl --assess` for the app and the dmg.
5. Keeps the dmg and the zip as an artifact for 14 days. A GitHub release is the owner's decision.
6. Starts the app from that dmg on a second, clean Mac, where Ollama is installed but not running: the app starts it,
   reads a scanned letter and answers a question about it (`.github/scripts/mac-first-start.mjs`).

## Renewal

The membership is renewed every year. If it lapses, notarized releases keep working, but no new one can be signed. The
Developer ID certificate made on 19 Dec 2026 is valid until 18 Jan 2028; the API key until it is revoked.
