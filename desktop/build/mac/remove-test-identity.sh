#!/bin/bash
# Takes the identity of make-test-identity.sh off the CI runner again: its keychain, the trust and the certificate. After
# it this Mac knows the certificate as little as the Mac of a user does. No command may wait for a person: each has 20
# seconds, says how it ended, and has a second way where there is one. Fails when anything of the identity is left.
#   bash build/mac/remove-test-identity.sh <the folder given to make-test-identity.sh>
set -uo pipefail
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_OS:-}" = macOS ] || { echo "only on a macOS CI runner" >&2; exit 1; }
cd "$1" || exit 1
name='StarkLLM Test Signing (not from Apple)'
kc="$PWD/test-signing.keychain-db"
system=/Library/Keychains/System.keychain
# a command with a time limit (142: it waited too long)
limit() { /usr/bin/perl -e 'alarm 20; exec @ARGV or exit 127' "$@" </dev/null; local r=$?; echo "ended with $r: $*"; return $r; }
as_root() { sudo -n /usr/bin/perl -e 'alarm 20; exec @ARGV or exit 127' "$@" </dev/null; local r=$?; echo "ended with $r: sudo $*"; return $r; }
trusted() { limit security verify-cert -c cert.pem -p codeSign -L >/dev/null 2>&1; }

trusted && echo "at first: trusted" || echo "at first: not trusted, so the last check below says nothing about the trust"

limit security delete-keychain "$kc" || {
  # shellcheck disable=SC2046
  limit security list-keychains -d user -s $(security list-keychains -d user | tr -d '"' | grep -vF "$kc")
  rm -f "$kc"
}
as_root security remove-trusted-cert -d "$PWD/cert.pem" || {
  # macOS may want a person for a change of the trust settings: on this throw-away machine the rule is changed first
  as_root security authorizationdb write com.apple.trust-settings.admin allow
  as_root security remove-trusted-cert -d "$PWD/cert.pem"
}
as_root security delete-certificate -c "$name" "$system"

left=0
[ ! -e "$kc" ] || { echo "left: the keychain"; left=1; }
! limit security find-certificate -c "$name" "$system" >/dev/null 2>&1 || { echo "left: the certificate"; left=1; }
! trusted || { echo "left: the trust"; left=1; }
[ $left = 0 ] && echo "this Mac does not know the certificate any more"
exit $left
