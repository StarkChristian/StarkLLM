# Kit for real networks

The job list for phones away from home ([docs/design/phone-anywhere.md](../../../docs/design/phone-anywhere.md) 5.5)
needs real networks: a carrier NAT, another home router, a relay on the internet. This kit checks the jobs that do not
need a real phone, with the same code the app uses for the way (the phone link, the relay client, the UDP direct way)
and a stand-in for the engine, so no document, model or account of the user is involved. The phone app's own behaviour
(the top bar, an answer while the network changes) still needs a real phone.

Needs Node 22 or newer and `npm ci` in `relay/` and `desktop/`.

## On the test PC (instead of StarkLLM, which stays closed)

```
node relay/lab/real/pc.js --relay wss://<relay host> --phones 2 --out <folder>
```

It pairs two phone stand-ins on its own loopback, puts them "away from home", and writes `phone-1.json` and
`phone-2.json` to the folder. These two files are the only secrets of the run: copy them to the laptop by hand and
nowhere else. Then type:

- `status`: the relay state, the UDP way, the relay's switch, the phones (a line also comes whenever one changes)
- `remove <n>`: removes phone n, as "Remove" in the app does
- `away <n> off|on`: phone n's "away from home" switch
- `quit`: stops, and deletes the pairing files and the PC folder of the run

## On a laptop on another network

```
node relay/lab/real/phone.js phone-1.json check
node relay/lab/real/phone.js phone-1.json watch --seconds 300
```

`check` goes the whole way once, as the Android app does: the first answer through the relay, the offer, the STUN
server (stun.cloudflare.com, as in the app), the UDP punch, 2 MB over the way that was found and 2 MB through the relay.
`watch` asks once a second through the relay and prints a line whenever the answer changes.

Every line of both scripts is free of keys, tokens and addresses: send them back as they are.

## The jobs

| Job (5.5) | Where | Run | Expected |
|---|---|---|---|
| 1. mobile data | laptop on a phone's hotspot | `check` | `first.via` relay within a few seconds; `result` relay or direct; both `_2mb_ok` true |
| 2. another home Wi-Fi | laptop on another router | `check` | `result` direct, `direct_2mb_ok` true |
| 4. `relay-direct off` | the relay host, then the laptop | `watch`, then `relay-direct off` on the relay | within 5 s `no direct way offered`, never refused; `check` gives `offer` 409 direct-off |
| 5. remove a phone | PC and two laptops (or two windows) | `watch` with phone-1 and phone-2, then `remove 1` | phone-1 refused (by the relay once each phone has a relay id of its own, else by the PC), phone-2 keeps answering |

Jobs 3 (Wi-Fi to mobile data during an answer), 6 (IPv6) and 7 (a router port by UPnP) need the real app.
`relay/lab-kit.test.js` runs both scripts against a local relay, so the kit keeps working.
