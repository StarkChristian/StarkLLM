#!/bin/bash
# A self-signed code signing identity in a keychain of its own, for the signing dry run (signing-dry-run.yml) on a CI
# runner only: it adds a keychain to the search list and trusts the certificate for code signing on that machine, so
# it refuses to run anywhere else. Not a Developer ID: Gatekeeper and notarization cannot be tested with it.
#   bash build/mac/make-test-identity.sh <folder>   ->   id=<SHA-1> and keychain=<file> (for $GITHUB_OUTPUT)
set -euo pipefail
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_OS:-}" = macOS ] || { echo "only on a macOS CI runner" >&2; exit 1; }
dir=$1
mkdir -p "$dir"
cd "$dir"
pass=$(/usr/bin/openssl rand -hex 16)
cat > cert.cnf <<'CNF'
[req]
distinguished_name = dn
x509_extensions = ext
prompt = no
[dn]
CN = StarkLLM Test Signing (not from Apple)
[ext]
basicConstraints = critical, CA:false
keyUsage = critical, digitalSignature
extendedKeyUsage = critical, codeSigning
CNF
/usr/bin/openssl req -new -x509 -newkey rsa:2048 -nodes -days 2 -config cert.cnf -keyout key.pem -out cert.pem 2>/dev/null
/usr/bin/openssl pkcs12 -export -inkey key.pem -in cert.pem -out id.p12 -passout "pass:$pass"
kc="$PWD/test-signing.keychain-db"
security create-keychain -p "$pass" "$kc"
security set-keychain-settings "$kc"
security unlock-keychain -p "$pass" "$kc"
security import id.p12 -k "$kc" -P "$pass" -T /usr/bin/codesign >/dev/null
security set-key-partition-list -S apple-tool:,apple: -s -k "$pass" "$kc" >/dev/null
# shellcheck disable=SC2046
security list-keychains -d user -s "$kc" $(security list-keychains -d user | tr -d '"')
sudo security add-trusted-cert -d -r trustRoot -p codeSign -k /Library/Keychains/System.keychain cert.pem
rm -f key.pem id.p12
id=$(/usr/bin/openssl x509 -in cert.pem -noout -fingerprint -sha1 | sed 's/.*=//; s/://g')
security find-identity -v -p codesigning "$kc" >&2
echo "id=$id"
echo "keychain=$kc"
