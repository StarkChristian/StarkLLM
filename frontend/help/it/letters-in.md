---
title: Lettere, scansioni ed e-mail
summary: Legga foto e scansioni nella Sua lingua, importi lettere da una cartella dello scanner o dalle e-mail e inserisca i Suoi dati per le lettere di risposta.
keywords: OCR, scansione, scanner, foto, immagine, riconoscimento del testo, lingua di lettura, cartella monitorata, cartella dello scanner, e-mail, email, posta, IMAP, Gmail, password per le app, allegati, lettere, lettera di risposta, indirizzo, mittente
---

StarkLLM può leggere le lettere che fotografa o scansiona e può raccogliere da solo le nuove lettere da una cartella o dalle e-mail. Tutte queste pagine si trovano in **Impostazioni** > **Documenti e lettere**.

## Lettura di foto e scansioni {#ocr}

Apra **Lettura di foto e scansioni**. StarkLLM legge foto e scansioni su questo computer. Dieci lingue sono incluse nel programma: inglese, cinese, spagnolo, arabo, francese, tedesco, giapponese, turco, persiano e italiano. Finché Lei non sceglie, sono spuntati l'inglese, il tedesco e la lingua dell'app.

1. Spunti le lingue delle Sue lettere, al massimo quattro insieme. Più lingue rendono la lettura più lenta e meno sicura.
2. Se una lingua non è installata, scelga prima **Scarica** accanto ad essa. Solo questo download usa Internet e non viene inviato nulla su di Lei o sui Suoi documenti.
3. Scelga **Salva lingue**.

Un documento già letto viene riletto solo dopo **Reindicizza**. Se una lettera sembra essere in una lingua non attiva, il documento mostra un pulsante come **Attiva spagnolo** o **Scarica polacco**.

Si legge meglio una foto nitida, dritta e con buona luce. Le lettere in arabo e in persiano vengono lette in modo meno affidabile di quelle in inglese e in tedesco: confronti nomi, importi e date con la lettera.

Se il testo non può essere riconosciuto, l'immagine viene letta da un modello di IA e StarkLLM non ne ricava date, importi né scadenze.

Quando le cifre di una risposta possono provenire da una foto o da una scansione, sotto la prima risposta al riguardo e nella finestra delle fonti compare una riga: «Letto da un'immagine: controlli gli importi, le date e i numeri sull'originale.» Lo faccia per tutto ciò che conta: un numero letto male ha lo stesso aspetto di uno giusto.

> **Nota:** Solo l'amministratore di questo StarkLLM (il suo primo account) può aggiungere lingue o scegliere quali vengono lette.

## Lettere da una cartella {#folder}

Apra **Lettere da una cartella** per monitorare una cartella, per esempio quella in cui salva lo scanner.

1. Inserisca la **Cartella** oppure, nell'app desktop, usi **Scegli cartella…**.
2. Scelga l'**Area di lavoro** la cui posta in arrivo riceve le lettere.
3. Se vuole, spunti **Importare anche i file già presenti nella cartella** e **Spostare i file importati in una sottocartella "imported"**. Senza la seconda opzione, i Suoi file restano dove sono.
4. Scelga **Aggiungi cartella**.

Vengono importati i PDF, le immagini e i file Word che si trovano direttamente in quella cartella (non i file oltre i 100 MB). Le lettere che arrivano mentre StarkLLM è chiuso vengono importate all'avvio successivo. **Cronologia delle importazioni** elenca ogni file (**Riprova** ripete un'importazione non riuscita); **Non controllare più** rimuove una cartella.

## Lettere dalle e-mail {#mail}

Apra **Lettere dalle e-mail**. StarkLLM prende gli allegati (PDF, immagini, Word) delle nuove e-mail e li aggiunge a un'area di lavoro. Si limita a leggere: non sposta, non elimina e non invia mai un'e-mail, e il testo dell'e-mail non viene salvato. Gli account si possono aggiungere solo nell'app desktop, che conserva la password nell'archivio chiavi di Windows.

1. Scelga **Aggiungi un account e-mail**.
2. Inserisca **Server di posta (IMAP)**, **Cifratura**, **Porta**, **Nome utente**, **Password o password per le app** e l'**Area di lavoro**. Per Gmail usi una password per le app. Outlook.com e Microsoft 365 non sono ancora supportati.
3. Se vuole, modifichi **Cartelle da controllare** (**Mostra cartelle** le elenca), i filtri per mittente e oggetto e **Controlla ogni (minuti)**.
4. Scelga **Salva account**.

Vengono importate solo le e-mail che arrivano dopo l'aggiunta dell'account. **Importa messaggi precedenti** recupera quelle precedenti a partire da un giorno che sceglie Lei. **Controlla ora** controlla subito. **Segna come lette le e-mail importate** è disattivato per impostazione predefinita, così nella Sua casella di posta non cambia nulla. Quando è attiva la modalità completamente offline, nessuna e-mail viene controllata.

## I Suoi dati per le lettere {#details}

Apra **I Suoi dati per le lettere** e compili **Nome e cognome**, **Via e numero civico**, **CAP**, **Città o comune** e, se vuole, **Paese (facoltativo)**. Scelga **Salva**. Le lettere di risposta dalla [posta in arrivo](help:inbox-deadlines#inbox) usano questi dati come mittente. Sono salvati solo su questo computer, cifrati quando la protezione è attiva. StarkLLM non invia mai lettere.
