---
title: Scansionare le lettere
summary: Scansioni una lettera con uno scanner della Sua rete domestica, faccia salvare lo scanner in una cartella oppure la fotografi con il telefono, e ottenga pagine che si leggono bene.
keywords: scansione, scansionare, scanner, scansionare una lettera, scanner di rete, stampante, multifunzione, alimentatore, vetro, fronte e retro, due lati, pagine, PDF, foto, telefono, fotocamera, dpi, indirizzo, indirizzo IP
---

Ci sono tre modi per portare una lettera cartacea in StarkLLM. Ognuno finisce nella **Posta in arrivo**, dove la lettera viene letta come qualsiasi altro documento.

1. **Scansiona una lettera** nella **Posta in arrivo**: uno scanner della Sua rete domestica scansiona direttamente in StarkLLM, senza installare alcun driver.
2. **Lettere da una cartella**: il Suo scanner, o la sua app, salva in una cartella e StarkLLM raccoglie le lettere da lì.
3. **Una foto con il telefono**: l'app StarkLLM per Android invia la foto a questo computer.

## Scansionare con il pulsante di scansione {#scan}

Molti scanner di rete e stampanti multifunzione degli ultimi dieci anni possono scansionare direttamente in StarkLLM. Lo scanner e questo computer devono trovarsi nella stessa rete domestica e l'interruttore della privacy deve essere su **Connesso**.

1. Apra **Posta in arrivo** e scelga **Scansiona una lettera**.
2. StarkLLM cerca per alcuni secondi gli scanner nella Sua rete domestica. Scelga il Suo dall'elenco. La prima volta, uno scanner trovato nella rete viene aggiunto all'elenco per le volte successive.
3. Sotto **Dov'è la lettera?** scelga **Sul vetro** oppure **Nell'alimentatore**. Con l'alimentatore può spuntare **Entrambi i lati** se il Suo scanner sa scansionare entrambi i lati. Scelga **Grigio (il migliore per leggere)** oppure **Colore** e l'**Area di lavoro** che riceve la lettera.
4. Metta la lettera come indicato nella finestra e scelga **Scansiona**. Le pagine compaiono come piccole immagini.
5. Controlli le pagine. **Ruota** ruota una pagina, **Sposta prima** e **Sposta dopo** cambiano l'ordine, **Rimuovi** toglie una pagina. **Scansiona altre pagine** aggiunge le pagine successive alla stessa lettera.
6. Scelga **Aggiungi alla posta in arrivo**. Tutte le pagine diventano un unico PDF e StarkLLM inizia a leggerlo.

Se chiude la finestra prima di **Aggiungi alla posta in arrivo**, le pagine vengono scartate. Di una scansione non terminata non viene conservato nulla.

### Se non viene trovato nessuno scanner {#find}

Alcuni scanner non rispondono alla ricerca, oppure la rete domestica non la inoltra. In tal caso digiti l'indirizzo dello scanner in **Indirizzo dello scanner, ad esempio 192.168.1.40** e scelga **Aggiungi scanner**. L'indirizzo è indicato sul display dello scanner o nella sua pagina di rete, oppure nell'elenco dei dispositivi del router di casa. Se il Suo scanner usa un'altra porta, la aggiunga dopo i due punti, ad esempio `192.168.1.40:8080`.

Controlli anche che lo scanner sia acceso e collegato alla stessa rete di questo computer e che non si tratti di una rete per gli ospiti. Se il Suo scanner non può scansionare tramite la rete, usi invece [Lettere da una cartella](help:letters-in#folder).

Solo l'amministratore di questo StarkLLM (il suo primo account) può aggiungere uno scanner o rimuoverlo dall'elenco con **Rimuovi scanner** (il cestino accanto al suo nome). Tutti possono scansionare con uno scanner presente nell'elenco.

### Messaggi dello scanner {#messages}

- **L'alimentatore è vuoto**: metta le pagine nell'alimentatore e scelga di nuovo **Scansiona**.
- **Carta inceppata nello scanner** oppure **Il coperchio o l'alimentatore dello scanner è aperto**: elimini l'inceppamento o chiuda il coperchio sullo scanner stesso, poi scansioni di nuovo.
- **Lo scanner è occupato**: qualcun altro sta scansionando o stampando. Attenda un momento.
- **Lo scanner non risponde**: potrebbe essere spento, in standby o in un'altra rete. Lo riattivi e riprovi.
- **Lo scanner si presenta in modo diverso da prima**: se ha sostituito lo scanner o lo ha ripristinato, lo rimuova dall'elenco e lo aggiunga di nuovo. Se non lo ha fatto, chieda a chi si occupa della Sua rete prima di proseguire.

> **Nota:** Il pulsante di scansione parla solo con lo scanner della Sua rete domestica. Le Sue pagine vanno dallo scanner a questo computer e da nessun'altra parte. StarkLLM rifiuta gli indirizzi su Internet. In **Offline** e **Riservato** il pulsante di scansione è disattivato; passi a **Connesso** per usarlo.

## Scansionare in una cartella {#folder}

Quasi ogni scanner può salvare in una cartella, con i propri pulsanti («scansione su cartella» o «scansione su PC») oppure con il programma o l'app in dotazione. Lo imposti in modo che salvi i file PDF in una cartella di questo computer, poi apra **Impostazioni** > **Documenti e lettere** > **Lettere da una cartella** e aggiunga quella cartella. Ogni nuova scansione al suo interno compare da sola nella **Posta in arrivo**. Veda [Lettere da una cartella](help:letters-in#folder).

## Fotografare una lettera con il telefono {#phone}

Con l'app StarkLLM per Android associata a questo computer può fotografare una lettera e inviarla. Il computer legge la foto; veda [Inviare una foto o un documento](help:phone#phone).

## Pagine che si leggono bene {#tips}

StarkLLM legge ogni parola su questo computer. Quanto migliore è la pagina, tanti meno sono gli errori in nomi, importi e date.

- Scansioni in grigio a 300 dpi. Il colore serve solo per i moduli colorati: rende il file più grande senza migliorare la lettura.
- Scansioni tutta la pagina con un piccolo margine bianco, ben distesa, senza pieghe sul testo.
- Una lettera per scansione. Una lettera con più pagine va bene: scansioni tutte le sue pagine insieme.
- Per una foto: luce del giorno laterale, niente flash, telefono tenuto dritto sopra la pagina e pagina su un tavolo scuro, in modo che i bordi siano ben visibili.

Le lettere in arabo e in persiano vengono lette in modo meno affidabile di quelle in inglese e in tedesco. Confronti nomi, importi e date con la lettera cartacea, come spiega [Lettura di foto e scansioni](help:letters-in#ocr).
