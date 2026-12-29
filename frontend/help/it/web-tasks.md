---
title: Attività web e terminale
summary: Lasci che StarkLLM svolga un'attività sui siti web nel proprio browser, la ripeta secondo una pianificazione o lavori in una cartella di progetto, chiedendo sempre conferma prima dei passaggi rischiosi.
keywords: attività web, browser, Lucy by StarkLLM, sito web, voli, prezzi, prendere il controllo, fermare, pianificare, ripetere, terminale, cartella di progetto, comandi, file, banner dei cookie
---

Con un'attività web, StarkLLM lavora per Lei sui siti web, per esempio per confrontare i prezzi. Usa una propria finestra del browser, **Lucy by StarkLLM**, mai il Suo browser. Le attività web e il terminale funzionano solo nell'app desktop su Windows, non ancora su Mac. Le attività web richiedono l'interruttore della privacy su **Connesso**.

## Avviare un'attività web {#start}

1. Nella chat, apra il menu **+** e scelga **Attività web** in **Modalità**. Nella casella dei messaggi compare un'etichetta blu **Attività web**.
2. Scriva l'attività, per esempio "Trova il treno più economico da Berlino ad Amburgo venerdì prossimo", e la invii.
3. StarkLLM apre la sua finestra del browser. Una scheda nella chat elenca i passaggi.

Mentre l'IA lavora, una cornice viola circonda la pagina e i Suoi clic non la raggiungono. Per fare qualcosa Lei stesso, scelga **Prendi il controllo**; quando ha finito, scelga **Restituisci a StarkLLM**. **Ferma** nella finestra del browser termina l'attività, e lo stesso vale se chiude la finestra.

StarkLLM chiede prima di agire:

- Prima di un clic che può prenotare, inviare o eliminare, la scheda Le chiede di scegliere **Permetti questo clic** o **Non permettere**.
- Pagare, comprare, fare bonifici e accedere sono sempre passi Suoi. StarkLLM non preme un pulsante che riconosce come pagamento, acquisto o spostamento di denaro, nemmeno dopo un sì: l'attività si ferma prima e Le dice quale passo resta a Lei. Se non è sicuro, prima Glielo chiede.
- StarkLLM guarda anche la pagina stessa e, nel dubbio, chiede invece di fermarsi. Quando si presentano insieme più segni di pagamento (per esempio una pagina di pagamento con un campo per una carta, o un modulo per un numero di conto e un importo), non preme alcun pulsante che esegua un'azione e non invia nulla del modulo, qualunque cosa dica il pulsante; l'attività si ferma lì e Le dice quale passo resta a Lei. Quando c'è un solo segno (per esempio una carta salvata o un totale con un modo per pagare), prima Le chiede. Scelga **Permetti questo clic** solo se il clic non paga, non acquista e non esegue un accesso; altrimenti scelga **Non permettere** e lo faccia Lei. Un pulsante il cui nome intero è una parola di pagamento, come "Acquista ora", ferma comunque l'attività.
- StarkLLM non digita mai password, dati di pagamento o codici, non risponde mai a un controllo che verifica che Lei sia una persona e non spunta mai una casella che accetta condizioni. Svolga questi passaggi Lei stesso nella finestra, poi prema **Continua** (o **Salta**).
- Prima di lavorare su un sito di banche, pagamenti, salute o pubblica amministrazione, chiede: **Consenti per questa attività**, **Consenti sempre questo sito**, **Non ora** o **Mai su questo sito**. I siti per adulti sono bloccati.
- Al primo banner dei cookie, chiede una volta se **Accetta** i cookie o vuole **Solo i necessari**, e ricorda la Sua risposta per tutti i siti web.

Al termine dell'attività, la risposta resta nella chat. Può usare **Salva questa pagina nello spazio di lavoro** e fare domande su di essa in seguito. **Apri Lucy by StarkLLM** apre il browser per il Suo uso personale. Le attività web funzionano molto meglio con un modello locale più grande (14B o più).

## Il browser per Lei {#browser}

Il pulsante grande **Apri il browser**, sopra il menu, apre la finestra del browser in qualsiasi momento. Avvisa anche quando Lucy ha bisogno di Lei; la sua domanda è nella chat.

- Scriva in alto un indirizzo web o una ricerca. Le ricerche vanno a DuckDuckGo, e solo quando preme `Enter`.
- Può aprire più schede, conservare pagine in **Preferiti** e ritrovare le pagine visitate in **Cronologia**. Entrambi restano cifrati e solo su questo computer.
- La pagina iniziale mostra **Usati spesso** e **Riprenda da dove era rimasto**. **Cancella la cronologia** svuota entrambi.

Il browser è spento nelle modalità **Offline** e **Riservato**.

## Attività web pianificate {#scheduled}

Dopo un'attività web conclusa, scelga **Ripeti questa attività**, selezioni **ogni giorno** o **ogni settimana**, un giorno e un orario, e clicchi su **Pianifica**. Un'attività pianificata si esegue da sola mentre StarkLLM è in esecuzione e online. Si limita a guardare: a ogni domanda risponde "no", quindi non acquista, non prenota e non invia mai nulla. Usa i Suoi accessi solo se spunta **Può usare i Suoi accessi di Lucy by StarkLLM**. Una notifica La avvisa quando una risposta è cambiata. Se un'esecuzione si ferma prima di un passo che spetta a Lei, non conta come conclusa: l'ultima risposta resta com'era.

Le gestisce in **Impostazioni** > **Privacy e permessi**, in **Attività web pianificate**: **Esegui ora**, **Pausa**, **Rimuovi** e **Ultima risposta**.

## Lavorare in una cartella di progetto {#project-folder}

Prima attivi **Mostra il terminale nel menu +** in **Impostazioni** > **Privacy e permessi**. Poi apra il menu **+** nella chat, scelga **Terminale** in **Modalità** e scelga una cartella di progetto (non un'intera unità, la Sua cartella utente o una cartella di sistema). StarkLLM può quindi leggerne e modificarne i file ed eseguire comandi al suo interno. Funziona anche in modalità Offline, ma non in modalità Riservato.

- Ogni modifica a un file viene mostrata prima: **Applica questa modifica**, **Applica tutte le modifiche di questa attività** o **Non modificare**.
- Ogni comando chiede: **Esegui una volta** o **Non eseguire**. Solo per `git status`, `git diff`, `git log`, `git show` e `git branch` c’è anche **Consenti questo comando per l’attività**. I test, gli script, i comandi che usano internet e i comandi concatenati (più comandi in una riga) chiedono ogni volta. La domanda mostra il comando esattamente come viene eseguito: i caratteri invisibili sono scritti come `⟨U+200B⟩` e ogni parte di un comando concatenato è elencata su una riga a parte. Alcuni comandi che si limitano a guardare vengono eseguiti senza chiedere.
- StarkLLM può chiedere un'ulteriore conferma in una finestra a parte. Se non la vede, clicchi su StarkLLM nella barra delle applicazioni.
- Dopo l'attività, **Annulla le modifiche ai file** ripristina i file. Le modifiche fatte dai comandi, come i pacchetti installati, non vengono annullate.

Per smettere di usare la cartella, clicchi sulla **x** (**Non usare più questa cartella**) dell'etichetta **Terminale** nella casella dei messaggi.
