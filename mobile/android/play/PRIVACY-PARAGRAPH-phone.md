# Privacy policy: paragraph for the phone app (draft for Line G, not deployed)

For `https://www.starkllm.com/privacy-policy`, section about the phone app. The words follow the code
(`docs/privacy-network.md` rows D11, D14, D14b, D14d; `relay/server.js`) and the Data safety answers in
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
  between your phone and your computer, so the relay cannot read what passes through it. The relay sees your phone's
  and your computer's IP address while a connection is open. It uses them only to make the connection and to limit
  misuse, keeps them in memory only, and writes no record of them.
- If "Try a direct connection first" is switched on at the computer, the phone and the computer may each ask
  Cloudflare's public STUN server (stun.cloudflare.com) for their public address. Cloudflare, Inc. sees the IP address
  of the phone or computer for that request, as any server does. The request contains nothing else: no name, no
  account, no content. StarkLLM does not control what Cloudflare does with this; see Cloudflare's privacy policy.

To stop all of this, switch off "Phones away from home" on your computer, or remove the phone there. Uninstalling the
app deletes everything it kept on the phone.
```

Before it goes live, check:
- that the computer's settings still use the names "Phones away from home" and "Try a direct connection first" in the
  language of each page;
- that the iPhone app connects the same way (Line M); if not, name only Android here.
