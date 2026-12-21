#!/bin/bash
# Puts the six secrets of a Mac release into GitHub (docs/mac-release-secrets.md). The owner starts it himself:
#
#     packaging/macos/set-release-secrets.sh <folder>
#
# <folder> holds the exported certificate (one .p12) and the App Store Connect API key (AuthKey_<KEYID>.p8), readable by
# its owner only. The password of the .p12 and the Issuer ID are typed here. No secret is printed, written to a file or
# given as an argument of a program (arguments are visible to every program of this Mac).
#   --check   looks at the files and the password, and sets nothing
set -euo pipefail
set +x

repo=StarkChristian/StarkLLM
check=
if [ "${1:-}" = --check ]; then check=1; shift; fi
folder=${1:-}
fail() { echo "$*" >&2; exit 1; }

# before anything is typed: GitHub's program, also where a Terminal does not look by itself
PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/bin:$HOME/.local/bin"
[ -n "$check" ] || gh auth status >/dev/null 2>&1 || fail "GitHub's program gh is missing or not signed in (gh auth login)"

[ -d "$folder" ] || fail "usage: $0 [--check] <folder with the .p12 and the AuthKey_….p8>"
[ "$(stat -f %Lp "$folder")" = 700 ] || fail "the folder is readable by others; first: chmod 700 '$folder'"
shopt -s nullglob
p12=("$folder"/*.p12)
p8=("$folder"/AuthKey_*.p8)
[ ${#p12[@]} = 1 ] || fail "exactly one .p12 file is needed, found: ${#p12[@]}"
[ ${#p8[@]} = 1 ] || fail "exactly one AuthKey_….p8 file is needed, found: ${#p8[@]}"
key_id=$(basename "${p8[0]}" .p8); key_id=${key_id#AuthKey_}
[[ $key_id =~ ^[A-Z0-9]{10}$ ]] || fail "the name of the .p8 file holds no Key ID (AuthKey_<10 letters and digits>.p8)"
grep -q "BEGIN PRIVATE KEY" "${p8[0]}" || fail "the .p8 file is not a private key"

read -r -s -p "Password of the .p12 file (not shown): " password; echo
[ -n "$password" ] || fail "no password"
read -r -p "Issuer ID (App Store Connect, above the list of the team keys): " issuer
[[ $issuer =~ ^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$ ]] || fail "this is no Issuer ID"

# the password goes in by standard input; only the certificate's name comes out
# printf is built into bash: no program argument, and no temporary file as a here-string would make in bash 3.2
name=$(printf '%s\n' "$password" | /usr/bin/openssl pkcs12 -in "${p12[0]}" -passin stdin -nokeys -clcerts 2>/dev/null |
  /usr/bin/openssl x509 -noout -subject 2>/dev/null) || fail "the .p12 does not open with this password"
[[ $name == *"Developer ID Application"* ]] || fail "this is no Developer ID Application certificate: $name"
[[ $name =~ OU\ ?=\ ?([A-Z0-9]{10}) ]] || fail "no Team ID in the certificate: $name"
team=${BASH_REMATCH[1]}
echo "Certificate: Developer ID Application, team $team. API key: $key_id."
if [ -n "$check" ]; then echo "Checked only, nothing was set."; exit 0; fi

put() { gh secret set "$1" --repo "$repo" >/dev/null; echo "set: $1"; }
base64 -i "${p12[0]}" | put MAC_CSC_LINK
printf %s "$password" | put MAC_CSC_KEY_PASSWORD
put APPLE_API_KEY <"${p8[0]}"
printf %s "$key_id" | put APPLE_API_KEY_ID
printf %s "$issuer" | put APPLE_API_ISSUER
printf %s "$team" | put APPLE_TEAM_ID
echo "Done. Next: Actions → Desktop release (macOS, Developer ID + notarization) → Run workflow."
