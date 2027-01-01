---
title: Documenti
summary: Aggiunga lettere, scansioni, foto e registrazioni a un'area di lavoro, le gestisca e registri una riunione su questo computer.
keywords: documenti, caricare, aggiungere file, lettera, scansione, foto, PDF, Word, registrazione, audio, riunione, trascrizione, reindicizzare, stato del documento, eliminare, pagina web, YouTube, nota
---

I documenti sono le lettere, le scansioni, le foto e i file che StarkLLM legge per Lei. Ogni documento appartiene a un'area di lavoro. StarkLLM lo legge su questo computer e poi può rispondere a domande su di esso.

## Aggiungere un documento {#add}

Può aggiungere file in diversi modi:

- Nella **Dashboard**, prema **Aggiungi una lettera o un documento**.
- Nella chat, prema **+** e poi **Aggiungi un file**.
- Trascini i file in un punto qualsiasi della finestra di StarkLLM.
- In **Gestisci documenti**, prema **Carica file**.
- In Windows faccia clic con il pulsante destro su un file, scelga **Apri con** e poi **StarkLLM**. Veda [Aprire con StarkLLM](help:documents#open-with).

I file vengono aggiunti all'area di lavoro aperta.

StarkLLM legge PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), EPUB, file di testo, Markdown, CSV, HTML, JSON, XML e log, e immagini (PNG, JPEG, WebP, TIFF). Un file può essere grande fino a 100 MB.

Un'e-mail salvata (file .eml) si può aggiungere come qualsiasi altro file. Anche i suoi allegati vengono letti e compaiono come documenti a sé.

Le registrazioni come MP3, M4A, WAV, OGG, FLAC, MP4, MOV o WebM vengono trascritte su questo computer, con gli orari. Una registrazione può essere grande fino a 500 MB e durare fino a quattro ore.

Mentre un file viene letto, può continuare a chattare.

## Gestire i Suoi documenti {#manage}

Nella chat, apra la sezione **Documenti** nella barra laterale e prema **Gestisci documenti**. La finestra **Documenti dell'area di lavoro** elenca tutti i documenti di quest'area di lavoro.

- Scriva in **Cerca documenti per nome...** oppure usi le schede (**File**, **Web**, **YouTube**, **GitHub**, **Note**) per trovare un documento.
- Ogni documento mostra il suo stato, per esempio **Indicizzato** (pronto), **Non riuscito** o **Mancante**.
- Selezioni un documento per vederne i dettagli e il testo letto da StarkLLM.

Per il documento selezionato può:

- **Apri**: visualizzarlo pagina per pagina, cercare al suo interno o premere **Scarica il file originale**.
- **Stato del documento**: vedere che cosa StarkLLM ha potuto leggere e che cosa potrebbe mancare.
- **Reindicizza**: leggere di nuovo il file e aggiornare la ricerca.
- **Sposta nel cestino** o **Elimina per sempre**: vedere [Cestino](help:documents#trash).

Può anche aggiungere **+ URL web**, **+ Video YouTube**, **+ Repository GitHub** e **+ Nuova nota**. I primi tre richiedono Internet, quindi funzionano solo quando l'interruttore della privacy è su **Connesso**.

## Tabelle in un PDF {#tables}

Se un PDF contiene una tabella con le linee, StarkLLM può mostrarla come tabella e salvarla come file.

1. In **Gestisci documenti**, selezioni il PDF e prema **Apri**.
2. Prema **Tabelle** in alto. Il numero accanto indica quante tabelle sono state trovate. **Testo** mostra di nuovo la pagina.
3. Le colonne hanno lettere e le righe numeri, come in un foglio di calcolo. **Scarica come CSV** o **Scarica come Excel (XLSX)** salva una tabella; **Tutte le tabelle come Excel (XLSX)** le salva tutte in un unico file.

Una risposta su un valore di una tabella ne indica la cella, per esempio «Tabella 1, B2»: colonna B, riga 2. Così può trovare il valore nella tabella e controllarlo.

Per un PDF aggiunto prima della versione 2.9.0, prema una volta **Reindicizza**, così le risposte possono indicare le celle. Una tabella senza linee viene letta come testo semplice.

## Aprire con StarkLLM {#open-with}

Nell'app desktop su Windows può aprire un file direttamente dalla sua cartella: ci faccia clic con il pulsante destro, scelga **Apri con** e poi **StarkLLM**. Funziona con PDF, Word (.docx), testo, Markdown e immagini fino a 100 MB. StarkLLM mostra il nome del file e chiede che cosa fare; prima non viene letto né aggiunto nulla.

- **Aggiungi e chiedi**: una copia va nello spazio di lavoro che sceglie. La ritrova lì e nelle risposte successive.
- **Chiedi soltanto**: fa domande sul file in questa finestra. Non vengono conservati né il file né le risposte, e il file viene letto solo su questo computer. Di un file lungo StarkLLM usa l'inizio e le parti adatte alla Sua domanda; per cercare in tutto il file, lo aggiunga.

Copi prima su questo computer un file che si trova su un altro computer o in rete.

## Cestino {#trash}

Le chat e i documenti che elimina vanno prima nel cestino. Può eliminare un documento in **Gestisci documenti**, nella sua riga della posta in arrivo o nella sua anteprima, e una chat nella barra laterale. Se è stato un errore, prema subito **Annulla**.

Il pulsante **Cestino**, in basso nella barra laterale, mostra che cosa c'è e da quando. Ciò che è nel cestino si trova ancora su questo computer, ma StarkLLM non lo usa: né in elenchi, ricerca o risposte, né per le scadenze, né sul telefono.

- **Ripristina** riporta una chat o un documento con tutto ciò che ha deciso al riguardo.
- **Elimina per sempre** e **Svuota il cestino** lo tolgono da questo computer, e ciò che StarkLLM ne aveva salvato viene sovrascritto. StarkLLM chiede prima; non si può annullare. I backup fatti prima potrebbero contenerlo ancora.
- Nulla viene eliminato da solo dal cestino: solo Lei lo svuota.

Se da una chat ha salvato informazioni nella memoria a lungo termine, StarkLLM chiede prima di eliminarla per sempre: **Tenerle nella memoria** o **Dimenticare anche queste**. Ogni account vede solo il proprio cestino. Una chat eliminata sul telefono va nel cestino del computer. In un'area di lavoro condivisa, l'elenco delle attività mostra «un documento eliminato» al posto del nome di un documento eliminato per sempre. Il primo avvio dopo un aggiornamento può richiedere alcuni minuti: StarkLLM riscrive i suoi dati una volta, dopo averne fatto una copia, e la schermata di avvio lo indica.

## Registrare una riunione {#meeting}

1. In **Gestisci documenti**, prema **Registra una riunione**.
2. Scelga l'**Area di lavoro per il documento**.
3. Nell'app desktop su Windows può spuntare **Registra anche l'audio di questo computer (una chiamata online su questo computer)**.
4. Avvisi tutti che sta registrando, poi spunti **Confermo che tutti i partecipanti a questa riunione hanno acconsentito alla registrazione.**
5. Prema **Avvia registrazione**. Usi **Pausa** e **Continua** secondo necessità, poi **Interrompi e trascrivi**.

La registrazione viene salvata ogni 15 secondi. Se è stata interrotta, la volta successiva la finestra propone **Trascrivi**. La riunione trascritta compare poi come documento nell'area di lavoro.

Selezioni la riunione in **Gestisci documenti** e prema **Riassumi la riunione** per ottenere **Decisioni**, **Punti aperti** e **Attività**. Controlli ogni attività e prema **Aggiungi all'elenco** per inserirla nell'elenco delle scadenze della posta in arrivo, oppure **Salta**. **Elimina l'audio, mantieni il testo** rimuove la registrazione ma conserva il testo.

> **Nota:** Tutto resta su questo computer: la registrazione, il testo e il riassunto.

## Tradurre una lettera {#translate}

Per leggere un’intera lettera nella Sua lingua, la apra nell’anteprima e prema **Traduci**. L’originale e una traduzione in parole semplici, nella lingua di StarkLLM, stanno affiancati, paragrafo per paragrafo. Per persiano e arabo la traduzione va da destra a sinistra.

- Un testo lungo va al modello in parti. Una barra mostra quante sono fatte, per esempio «Traduzione: 3 di 8 parti». **Ferma**, o la chiusura della vista, lo ferma; ciò che è tradotto resta.
- Dopo ogni parte StarkLLM controlla ogni paragrafo: importi, date, orari, IBAN, numeri di riferimento, nomi dopo un titolo, nomi di aziende con la forma giuridica, indirizzi e-mail e web devono comparire nella traduzione come nell’originale. Un paragrafo che non supera il controllo, o che il modello ha saltato, viene richiesto una volta da solo. Se è ancora sbagliato, una riga sotto dice «Controlli nell’originale: …» e mostra i valori. Non si indovina nulla.
- Una riga senza parole, come un numero di conto, viene copiata senza il modello.

**Copia la traduzione** copia la traduzione; può anche salvarla come Word o PDF. Porta la nota «Traduzione automatica con parole semplici. Vale l’originale.» **Traduci di nuovo** ricomincia.

Traduce solo un modello che gira su questo computer, mai un modello nel cloud. Senza un modello così legge «Per tradurre serve un modello che funzioni su questo computer.» Della traduzione non si conserva nulla.

## Compilare un modulo PDF {#forms}

Apra un modulo PDF nel visualizzatore: le sue caselle sono elencate sotto **Caselle di questo modulo**. Scelga una casella e prema **Cosa scrivo qui?** per farsela spiegare in parole semplici. In caso di dubbio, chieda all'ufficio che Le ha mandato il modulo.

Prema **Compila** perché StarkLLM proponga dei valori. Propone un valore solo dove lo ha dalla Sua memoria, e dice da dove viene, per esempio "Dalla Sua memoria: …". Dove non sa nulla, la casella dice "Non noto: lo scriva Lei". I numeri fiscali, di assicurazione, di documento d'identità e bancari non vengono mai inseriti da soli: compaiono come "Da controllare: …" e Lei preme **Usa** per prenderne uno. Una casella che riguarda un'altra persona dice "Riguarda un'altra persona: lo scriva Lei". Può cambiare ogni valore. Nell'originale non viene scritto nulla e le firme non vengono mai compilate. **Salva copia compilata** salva il risultato come nuovo documento e **Apri la copia compilata** lo mostra. La compilazione di un modulo resta su questo computer: la spiegazione viene dal modello di IA su questo computer, anche se nelle Impostazioni è scelto un servizio online, e gli altri passaggi non usano alcun modello di IA.

### Ricordarlo per il prossimo modulo {#form-memory}

Dopo **Salva copia compilata**, il modulo elenca ciò che ha scritto su di Lei, sotto **Ricordarlo per il prossimo modulo?**. Ogni riga è breve e usa le parole del modulo, per esempio "Data di nascita: 12/08/1964".

- Tutte le righe sono spuntate. Tolga la spunta a ciò che non vuole conservare. Non viene salvato nulla finché non preme **Ricorda quelli spuntati**.
- Documenti d'identità, numeri fiscali e di assicurazione, dati bancari (IBAN), caselle su altre persone e valori che vengono dalla Sua memoria non vengono mai proposti.
- Se la memoria è disattivata (**Usa la memoria**), non viene proposto nulla.
- Una riga ricordata è un normale ricordo. La vede sotto **Memoria a lungo termine** (veda [Memoria a lungo termine](help:memory#memory)) e può eliminarla lì con **Elimina ricordo**. Il modulo successivo la propone.

### Stampare il modulo {#form-print}

Prema **Stampa** per stampare il modulo con i valori che vede nelle sue caselle, anche prima di salvare una copia. StarkLLM prepara le pagine su questo computer e apre la finestra di stampa del Suo sistema. Le pagine restano nella memoria della finestra durante la stampa e poi vengono scartate; non viene creato alcun file per esse. Vengono stampate al massimo le prime 50 pagine. Se il modulo ne ha di più, compare "Vengono stampate solo le prime 50 pagine."
