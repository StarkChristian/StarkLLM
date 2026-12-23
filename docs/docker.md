# StarkLLM in Docker: accounts, key, updates

The installed app runs its engine without Docker. This page is for the engine in Docker (the advanced choice of the tray
menu, or a run from the source code).

## Key

`SECRET_KEY` signs the sessions and is how the desktop app and its engine know each other. The desktop app makes a random
key for its installation. A run from the source code without a key does not use the example key of `docker-compose.yml`,
which is published: on its first start the engine makes a random key of its own and keeps it in `data/engine-secret.key`
(since 2.8.2; an engine that ran with the example key before does the same on the update, and everyone signs in once
more). Only with `STARKLLM_ENV=development` is the example key used; the login page, Settings › Account and the engine's
log then say so. To choose the key yourself, set it in `.env` (all settings: [settings.md](settings.md)):

    python -c "import secrets; print(secrets.token_hex(32))"

To change it, put `SECRET_KEY=...` into the file `.env` next to `docker-compose.yml` and run `docker compose up -d`. A new
key ends all sessions and the pairings of phones. Documents, chats and passwords stay as they are: nothing that is stored
is encrypted with this key (protection at rest has a data key of its own). With an example key (development only; also the
one of the former `.env.example`) the desktop app does not use the engine, and the first account needs the command below.

## Accounts

* With a key of your own, accounts are created in the StarkLLM window (desktop app) or by the administrator (the first
  account). With the example key the web page adds accounts too, but not the first one.
* Without the desktop app, the first account (and any other) is created with a command:

      docker compose exec backend python -m app.create_account NAME

* The account "local" of the desktop app opens without a password as long as it is the only account, or is known to have
  none. When it was made by 2.7.0 or older, StarkLLM does not know that; it asks for a password for it before a second
  account is created. No chosen password is ever removed or bypassed. Without the desktop app:

      docker compose exec backend python -m app.local_password

  It asks for the password in the terminal. It refuses when the account has a chosen password (since 2.7.1).

## Account names

A name is stored as it is typed, in one form of each letter (NFKC). Next to it is its key (`core/names.py`, unique in the
database): no case, nothing invisible. A new name has no invisible characters, except the half-space (U+200C) between two
letters of Arabic script. Two names that differ only in half-spaces are one name; a space is not a half-space. Persian and
Arabic yeh (with alef maksura), kaf and digits are the same in the key, and Latin digits with them; the stored name stays as
it was typed. Latin and Cyrillic letters are not joined. Names of older versions keep working as they are.

## What Docker cannot protect

* Whoever may use Docker on this PC (administrators, the group `docker-users`) can read the data folder, the key in the
  container's environment, and the running engine.
* The ports are on 127.0.0.1: every user and program of this PC reaches them. What they can do there depends on the key
  and on the passwords of the accounts.
* Accounts separate the people who use StarkLLM; they do not protect the files on the disk. Protection at rest does
  (Settings › Protection).

## Updates and the way back

Before an update the app keeps the images of the running engine under the tag `rollback`. When the new engine does not
start, the app starts the kept images again, and uses them only when that engine proves itself; else it stops it again and
says so. Engines of 2.7.0 and older cannot: after the update from them there is no way back by itself (the images stay:
`docker images`).

When containers named `starkllm-backend` and `starkllm-frontend` of another copy of StarkLLM exist, their engine has another
key. The app says so and names the command that removes them; their documents stay in that copy's folder.

## Backups of older versions

A restore (zip or encrypted) brings the database of the backup to the current version before anything is replaced. When
that is not possible, nothing changes and the restore says so.
