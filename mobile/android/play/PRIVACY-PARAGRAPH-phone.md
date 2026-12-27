# Privacy policy: paragraph for the phone app (draft for Line G, not deployed)

For `https://www.starkllm.com/privacy-policy`, section about the phone app. The words follow the code
(`docs/privacy-network.md` rows D11, D14, D14b, D14d, which say that Cloudflare carries the relay's traffic;
`relay/server.js`, which reads Cloudflare's forwarded address) and the Data safety answers in
[DATA-SAFETY.md](DATA-SAFETY.md). They make no promise beyond that: no "safe", "private" or "compliant". Line G puts the
text in place and translates it for the website's languages; nothing goes live without the owner's OK.

```text
StarkLLM for Android and iPhone

The phone app talks only to the computers you paired with it. Your questions, the answers, photos, files and dictation
go from the phone to your own computer and nowhere else. StarkLLM has no account and no analytics, and it does not
collect them.

At home, the phone connects to your computer directly in your home network.

Away from home (only if you switched it on for this phone on your computer):
- The StarkLLM relay (relay.starkllm.com), run by us, connects your phone to your computer. The connection is encrypted
  between your phone and your computer, so neither the relay nor anyone on the way can read what passes through it. The
  relay sees your phone's and your computer's IP address while a connection is open. It uses them only to make the
  connection and to limit misuse, keeps them in memory only, and writes no record of them.
- The relay is reached through the network of Cloudflare, Inc., which passes each connection on to it. Cloudflare
  therefore also sees the IP address of your phone and your computer for these connections, but not their content.
  The relay and Cloudflare see only the IP addresses, when a connection is open and how much data passes.
- If "Try a direct connection first" is switched on at the computer, the phone and the computer may each ask
  Cloudflare's public STUN server (stun.cloudflare.com) for their public address. Cloudflare, Inc. sees the IP address
  of the phone or computer for that request, as any server does. The request contains nothing else: no name, no
  account, no content.
- StarkLLM does not control what Cloudflare does with these addresses; see Cloudflare's privacy policy.

To stop all of this, switch off "Phones away from home" on your computer, or remove the phone there. Uninstalling the
app deletes everything it kept on the phone.
```

Before it goes live, check:
- that the computer's settings still use the names "Phones away from home" and "Try a direct connection first" in the
  language of each page;
- the iPhone app connects the same way (Line G confirmed, 26 Dec 2026), so the heading names both apps.
- the German page carries the metadata point as: "Sie sehen nur die IP-Adressen, wann eine Verbindung besteht und
  wie viele Daten übertragen werden." Here "Sie" means the relay and Cloudflare (Line O checked the claim about content,
  27 Dec 2026).
