#!/bin/bash
# Takes the identity of make-test-identity.sh off the GitHub-hosted runner again, as well as it goes: its keychain, the
# trust and the certificate, so that this Mac knows the certificate as little as the Mac of a user does. The machine is
# thrown away after the job, so nothing here may stop the job: each command is tried once, has 20 seconds, and says how it
# ended. What is left is a warning of the job.
#   bash build/mac/remove-test-identity.sh <the folder given to make-test-identity.sh>
set -uo pipefail
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_OS:-}" = macOS ] && [ "${RUNNER_ENVIRONMENT:-}" = github-hosted ] || { echo "only on a GitHub-hosted macOS CI runner" >&2; exit 1; }
name='StarkLLM Test Signing (not from Apple)'
kc="$1/test-signing.keychain-db"
cert="$1/cert.pem"
system=/Library/Keychains/System.keychain
# a command with a time limit (142: it waited too long, for a person perhaps)
limit() { /usr/bin/perl -e 'alarm 20; exec @ARGV or exit 127' "$@" </dev/null; local r=$?; echo "ended with $r: $*"; return $r; }
as_root() { sudo -n /usr/bin/perl -e 'alarm 20; exec @ARGV or exit 127' "$@" </dev/null; local r=$?; echo "ended with $r: sudo $*"; return $r; }

limit security delete-keychain "$kc"
as_root security remove-trusted-cert -d "$cert"
as_root security delete-certificate -c "$name" "$system"

left=
[ ! -e "$kc" ] || left="$left keychain"
! limit security find-certificate -c "$name" "$system" >/dev/null 2>&1 || left="$left certificate"
! limit security verify-cert -c "$cert" -p codeSign -L >/dev/null 2>&1 || left="$left trust"
if [ -n "$left" ]; then
  said="Before the update test, this was left of the test certificate:$left. This Mac is not quite like the Mac of a user."
  echo "::warning::$said"
else
  said="Before the update test, nothing was left of the test certificate, as on the Mac of a user."
  echo "$said"
fi
[ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "$said" >>"$GITHUB_STEP_SUMMARY"
exit 0
