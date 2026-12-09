#!/usr/bin/env python3
"""The simulator for a CI test run, as an xcodebuild destination ("platform=iOS Simulator,id=<UDID>").

  python3 scripts/ci-simulator.py iPhone "iPhone 17 Pro" 26.2
  python3 scripts/ci-simulator.py iPad "iPad Pro 13-inch (M4)" 26.2

The name and iOS version are a preference, not a must: a runner image may lack them, or may not show its simulator
runtimes yet when the job starts (they are disk images that the simulator service mounts on first use). So this waits
up to WAIT seconds for an iOS runtime, then takes, in order:
  1. the preferred device on the preferred iOS version,
  2. the preferred device name on the newest iOS that has it,
  3. the newest iOS's device of that family (a "Pro" first, then the newest model),
  4. a new device of that family made on the newest iOS runtime (xcrun simctl create).
What it chose and why goes to stderr, so the run's log says which simulator the tests ran on.
"""
import json
import re
import subprocess
import sys
import time

WAIT = 300
STEP = 15


def simctl(*args):
    r = subprocess.run(['xcrun', 'simctl', *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or 'simctl %s failed' % ' '.join(args))
    return r.stdout


def version(text):
    return tuple(int(x) for x in re.findall(r'\d+', text))


def ios_runtimes():
    rts = json.loads(simctl('list', 'runtimes', 'available', '-j'))['runtimes']
    rts = [r for r in rts if r.get('platform', 'iOS') == 'iOS' and r.get('isAvailable', True)
           and r['identifier'].startswith('com.apple.CoreSimulator.SimRuntime.iOS-')]
    return sorted(rts, key=lambda r: version(r['version']), reverse=True)


def devices(runtime):
    return json.loads(simctl('list', 'devices', 'available', '-j'))['devices'].get(runtime['identifier'], [])


def say(text):
    print('ci-simulator: ' + text, file=sys.stderr)


def family_rank(family, name):
    # the Pro model first ("iPhone 17 Pro", "iPad Pro 13-inch"), then the newest model, then the bigger one
    return (name.startswith(family + ' Pro') or name.startswith(family + ' ') and name.split(' (')[0].endswith(' Pro'),
            version(name.split(' (')[0]), len(name))


def pick(family, name, os_version):
    rts = ios_runtimes()
    if not rts:
        return None
    say('iOS runtimes: ' + ', '.join(r['version'] for r in rts))
    listed = [(r, devices(r)) for r in rts]
    for r, ds in listed:  # 1
        for d in ds:
            if d['name'] == name and r['version'] == os_version:
                return d['udid'], '%s, iOS %s (preferred)' % (d['name'], r['version'])
    for r, ds in listed:  # 2
        for d in ds:
            if d['name'] == name:
                return d['udid'], '%s, iOS %s (preferred name; iOS %s not here)' % (d['name'], r['version'], os_version)
    newest, ds = listed[0]
    same = [d for d in ds if d['name'].startswith(family + ' ')]
    if same:  # 3
        d = max(same, key=lambda d: family_rank(family, d['name']))
        return d['udid'], '%s, iOS %s (newest available; %s not here)' % (d['name'], newest['version'], name)
    types = [t for t in newest.get('supportedDeviceTypes', []) if t.get('productFamily') == family]
    if not types:
        return None
    t = max(types, key=lambda t: family_rank(family, t['name']))  # 4
    udid = simctl('create', 'CI ' + t['name'], t['identifier'], newest['identifier']).strip()
    return udid, '%s, iOS %s (made for this run; no %s device was listed)' % (t['name'], newest['version'], family)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ('iPhone', 'iPad'):
        raise SystemExit('usage: ci-simulator.py iPhone|iPad [preferred name] [preferred iOS version]')
    family, name, os_version = (sys.argv[1:] + ['', ''])[:3]
    start = time.time()
    while True:
        try:
            chosen = pick(family, name, os_version)
        except (RuntimeError, ValueError, KeyError) as e:
            chosen = None
            say('simctl: %s' % e)
        if chosen:
            udid, why = chosen
            say(why)
            print('platform=iOS Simulator,id=' + udid)
            return
        if time.time() - start >= WAIT:
            subprocess.run(['xcrun', 'simctl', 'list', 'runtimes'])
            raise SystemExit('ci-simulator: no iOS simulator after %d s' % WAIT)
        say('no iOS simulator runtime yet, waiting')
        time.sleep(STEP)


if __name__ == '__main__':
    main()
