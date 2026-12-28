---
title: Backup and restore
summary: Make an encrypted backup of all your documents, chats and settings, back up automatically every week, and restore a backup.
keywords: backup, back up, restore, encrypted backup, automatic backup, passphrase, USB drive, NAS, cloud folder, starkbackup, zip, copy, recover data
---

A backup is one file with all your documents, chats and settings. Keep it on a USB drive, a NAS or in a cloud folder, away from this computer. Backups are made under **Settings** > **Protection and backup** > **Backup & Restore**. Only the administrator of this StarkLLM can make or restore backups.

## Make and restore backups {#backup}

### Make an encrypted backup

1. Under **Encrypted backup**, enter a passphrase of at least 12 characters twice.
2. Click **Make backup**. StarkLLM makes the backup and tests it right away by restoring it into a temporary folder and comparing it with your data.
3. When the test has passed, click **Save the backup file…** and choose where to keep it.

Write the passphrase down. If you lose it, nobody can open the backup, including us.

You can make a backup while StarkLLM is still reading documents. If the search index is in use at that moment, the page says that no backup was made: try again a little later. If it says that the search index seems to be damaged, close StarkLLM completely and open it again: it then checks the search index and tries to repair it. If that fails, the encrypted backup is made without the search index, and the page says so: documents, chats and settings are in it, saved memories are not. To get a working search index again, restore this backup: StarkLLM then reads all documents again, which can take a while. A copy without the search index has "-no-index" in its file name, and the automatic backup always keeps the newest complete copy.

### Back up automatically

In the desktop app, **Automatic backup** makes an encrypted backup once a week into a folder you choose, and tests it.

1. Under **Turn on automatic backup**, click **Choose folder…** and pick the folder, for example on a USB drive or a network folder.
2. Choose how many **Copies to keep**. When there are more, the oldest of StarkLLM's own backup files are replaced. Nothing else in the folder is touched.
3. Enter a passphrase twice and click **Turn on automatic backup**.

The passphrase is kept locked in the Windows key store of your account, so StarkLLM can make backups without asking. Write it down as well: after reinstalling Windows or on another computer you need it to open the backups. A cloud folder is fine, because the backup file is encrypted.

The page shows the last and the next backup. **Back up now** makes one at once, **Turn off** stops the weekly backups. If a backup fails, for example because the USB drive is not connected, the page says why and StarkLLM tries again later.

### Test a backup file

Under **Test a backup file**, choose a backup file, enter its passphrase and click **Test the backup**. StarkLLM unpacks it into a temporary folder and checks it. Your data is not changed.

### Restore from a backup

> **Note:** Restoring replaces all your current documents, chats and settings with the backup.

1. Under **Restore from a backup**, choose the backup file and enter its passphrase.
2. Tick **I understand that this replaces my current data** and click **Restore**.
3. StarkLLM tests the file first. A damaged file, a changed file or a wrong passphrase is refused, and nothing changes.
4. If StarkLLM asks you to, close it completely and open it again to finish the restore.

Your data from before the restore is kept aside on this computer. When you have checked the restored data, click **Delete the old data**. If protection is on, StarkLLM may show a **New recovery key for this computer**: write it down, it is shown only once.

### Older backups (.zip)

**Older backup (.zip)** makes and restores the earlier kind of backup, without a passphrase, with **Download Backup** and **Select Backup Zip**. Restoring such a file overwrites all your current data and cannot be undone. Prefer the encrypted backup. Keep such a file as private as your documents.
