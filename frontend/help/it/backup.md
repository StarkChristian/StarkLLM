---
title: Backup e ripristino
summary: Crei un backup cifrato di tutti i Suoi documenti, chat e impostazioni, faccia un backup automatico ogni settimana e ripristini un backup.
keywords: backup, copia di sicurezza, ripristino, ripristinare, backup cifrato, backup automatico, passphrase, chiavetta USB, NAS, cartella cloud, starkbackup, zip, copia, recuperare dati
---

Un backup è un unico file con tutti i Suoi documenti, chat e impostazioni. Lo conservi su una chiavetta USB, su un NAS o in una cartella cloud, lontano da questo computer. I backup si creano in **Impostazioni** > **Protezione e backup** > **Backup e ripristino**. Solo l'amministratore di questo StarkLLM può creare o ripristinare backup.

## Creare e ripristinare backup {#backup}

### Creare un backup cifrato

1. In **Backup cifrato**, inserisca due volte una passphrase di almeno 12 caratteri.
2. Clicchi su **Crea backup**. StarkLLM crea il backup e lo verifica subito, ripristinandolo in una cartella temporanea e confrontandolo con i Suoi dati.
3. Superata la verifica, clicchi su **Salva il file di backup…** e scelga dove conservarlo.

Annoti la passphrase. Se la perde, nessuno può aprire il backup, nemmeno noi.

Può creare un backup mentre StarkLLM sta ancora leggendo dei documenti. Se in quel momento l'indice di ricerca è in uso, la pagina dice che non è stato creato alcun backup: riprovi un po' più tardi. Se dice che l'indice di ricerca sembra danneggiato, chiuda completamente StarkLLM e lo riapra: l'indice di ricerca viene controllato e StarkLLM prova a ripararlo. Se non è possibile, il backup cifrato viene creato senza l'indice di ricerca e la pagina lo segnala: contiene i documenti, le chat e le impostazioni, ma non le memorie salvate. Per avere di nuovo un indice di ricerca funzionante, ripristini questo backup: StarkLLM rilegge allora tutti i documenti e può volerci un po' di tempo. Un backup senza l'indice di ricerca ha «-no-index» nel nome del file, e il backup automatico conserva sempre la copia completa più recente.

### Backup automatico

Nell'app desktop, **Backup automatico** crea una volta alla settimana un backup cifrato in una cartella di Sua scelta e lo verifica.

1. In **Attiva il backup automatico**, clicchi su **Scegli cartella…** e selezioni la cartella, per esempio su una chiavetta USB o una cartella di rete.
2. Scelga quante **Copie da conservare**. Quando ce ne sono di più, vengono sostituiti i file di backup più vecchi creati da StarkLLM. Nient'altro nella cartella viene toccato.
3. Inserisca due volte una passphrase e clicchi su **Attiva il backup automatico**.

La passphrase viene conservata, protetta, nell'archivio chiavi di Windows del Suo account, così StarkLLM può creare i backup senza chiedere. La annoti comunque: dopo una reinstallazione di Windows o su un altro computer Le servirà per aprire i backup. Una cartella cloud va bene, perché il file di backup è cifrato.

La pagina mostra l'ultimo e il prossimo backup. **Esegui backup ora** ne crea uno subito, **Disattiva** interrompe i backup settimanali. Se un backup non riesce, per esempio perché la chiavetta USB non è collegata, la pagina ne indica il motivo e StarkLLM riprova più tardi.

### Verificare un file di backup

In **Verifica un file di backup**, scelga un file di backup, inserisca la sua passphrase e clicchi su **Verifica il backup**. StarkLLM lo estrae in una cartella temporanea e lo controlla. I Suoi dati non vengono modificati.

### Ripristinare da un backup

> **Nota:** Il ripristino sostituisce tutti i Suoi documenti, chat e impostazioni attuali con il backup.

1. In **Ripristina da un backup**, scelga il file di backup e inserisca la sua passphrase.
2. Spunti **Capisco che questo sostituisce i miei dati attuali** e clicchi su **Ripristina**.
3. StarkLLM verifica prima il file. Un file danneggiato, un file modificato o una passphrase errata vengono rifiutati e non cambia nulla.
4. Se StarkLLM glielo chiede, lo chiuda completamente e lo riapra per completare il ripristino.

I dati che aveva prima del ripristino vengono messi da parte su questo computer. Dopo aver controllato i dati ripristinati, clicchi su **Elimina i dati precedenti**. Se la protezione è attiva, StarkLLM può mostrare una **Nuova chiave di ripristino per questo computer**: la annoti, viene mostrata una sola volta.

### Backup meno recenti (.zip)

**Backup meno recente (.zip)** crea e ripristina il tipo di backup precedente, senza passphrase, con **Scarica backup** e **Seleziona lo zip del backup**. Il ripristino di un file di questo tipo sovrascrive tutti i Suoi dati attuali e non può essere annullato. Preferisca il backup cifrato. Conservi un file di questo tipo con la stessa riservatezza dei Suoi documenti.
