---
title: Chat
summary: Faccia domande sulle Sue lettere e sui Suoi documenti, usi le opzioni della casella dei messaggi e ponga domande a margine.
keywords: chat, chiedere, domanda, risposta, messaggio, inviare, voce, microfono, immagine, fonti, esportare, riassumere, confrontare modelli, ricerca web, domanda a margine, ricordare
---

Faccia domande a StarkLLM sui Suoi documenti con parole Sue. Ogni chat appartiene a un'area di lavoro e ne usa i documenti.

## Fare una domanda {#ask}

1. Clicchi su **Chat** nella barra laterale. Una nuova chat mostra suggerimenti come **Cosa mi chiede questa lettera?**. Ne clicchi uno oppure scriva la Sua domanda.
2. Scriva nella casella **Scriva a StarkLLM o trascini qui un file...** e prema `Enter` per inviare. `Shift+Enter` o `Ctrl+Enter` va a capo.
3. Per parlare invece di scrivere, prema il microfono (**Registra messaggio vocale**), parli e poi prema **Ferma**. Le Sue parole vengono trascritte nella casella su questo PC.
4. Mentre una risposta viene scritta, prema **Interrompi generazione** per fermarla.

Se una risposta richiede troppo tempo su questo PC, non va persa: quello che era già scritto resta, e StarkLLM dice nella Sua lingua che il computer era troppo lento. Faccia allora una domanda più breve o più semplice, oppure prema **Apri l'hub dei modelli StarkLLM** e scelga un modello più veloce.

Sotto una risposta, **Documenti** o **Base di conoscenza** indica i file usati. Ci clicchi sopra per vedere i passaggi e aprire la pagina. Con i pulsanti sotto un messaggio può usare **Copia negli appunti**, **Modifica messaggio**, **Rigenera risposta**, **Ricorda questo**, **Riproduci audio** o **Salva questa risposta come Word o PDF**.

**Riproduci audio** legge la risposta nella lingua in cui è scritta. Se questo PC non ha una voce per quella lingua, StarkLLM lo dice sotto la risposta e, se ce n'è una, la propone con la sua dimensione. Tutte le voci sono in **Impostazioni** > **Aspetto e lingua** > **Lingue**; lì può anche rimuoverle.

Le date e i giorni della settimana in una risposta vengono controllati: se il modello di IA indica una data di scadenza o un giorno della settimana sbagliati, StarkLLM aggiunge una riga con quello corretto. Quando Lei chiede se deve pagare una lettera o un messaggio di testo incollato che mostra segni di truffa, la risposta inizia con l'avvertimento e non ripete il numero di conto né il beneficiario che vi compaiono.

C'è un contratto tra i Suoi documenti? Allora può chiedere: «Entro quando posso dare disdetta?» Se il contratto richiede la disdetta un certo tempo prima della fine, StarkLLM conta all'indietro dalla data di fine scritta nel contratto, non da oggi. Se il contratto non indica una data di fine chiara, StarkLLM non calcola alcun giorno: in tal caso controlli Lei il contratto.

Se una risposta scrive un giorno nel calendario persiano e in quello gregoriano e i due non coincidono, StarkLLM omette la data gregoriana quando quella persiana si trova nei Suoi messaggi o documenti. La data persiana non viene mai modificata.

StarkLLM calcola le date da solo e non lo lascia al modello di IA: i giorni tra due date, i giorni che mancano a una data, un termine come «entro 14 giorni dal ricevimento», i giorni lavorativi e le date del calendario persiano. Non conosce i giorni festivi, che quindi contano come giorni lavorativi. Controlli una data importante sulla lettera.

Sopra la conversazione trova **Domande a margine**, **Riassumi questa chat** ed **Esporta chat**. Passi con il puntatore su uno di questi pulsanti, o lo raggiunga con `Tab`, per leggere che cosa fa. Per rinominare, fissare, spostare o eliminare una chat, ci passi sopra con il puntatore nella barra laterale.

Anche i pulsanti della casella dei messaggi si spiegano da soli: passi con il puntatore su uno di essi, lo raggiunga con `Tab` o, su uno schermo tattile, lo tenga premuto a lungo, e un breve testo dice che cosa fa.

Sotto la casella del messaggio una riga ricorda sempre che le risposte vengono da un'IA e possono contenere errori.

Da tre domande in poi, accanto alla conversazione ci sono piccoli punti, uno per ogni domanda. Punti il mouse su un punto per vedere la domanda e l’inizio della risposta, e faccia clic per andarci. Il pulsante sopra i punti, **Domande di questa chat**, apre un elenco di tutte le domande con una ricerca. In una finestra stretta si vede solo questo pulsante.

## Dettare {#dictation}

La prima volta StarkLLM scarica un modello vocale, una sola volta (circa 150 MB), e mostra l'avanzamento. Dopo, le Sue parole restano su questo PC e internet non serve più. Il modello si avvia mentre Lei sta ancora parlando.

- Prima della prima dettatura StarkLLM Le chiede una sola volta quali lingue parla. Le lingue dell'app, di questo computer con le sue tastiere e delle Sue ultime chat sono già selezionate; basta un clic. Può cambiare la scelta in **Impostazioni** > **Aspetto e lingua** > **Lingue**, alla voce **Lingue che parlo**. Se sono più di una, dopo ogni dettatura dei pulsanti propongono la stessa registrazione nelle altre.
- I nomi dell'area di lavoro aperta e dei suoi documenti aiutano a scrivere bene i nomi. Restano su questo PC.
- Su un PC abbastanza veloce StarkLLM può proporre un modello vocale più grande, che fa meno errori. Viene scaricato solo se Lei accetta; la dimensione è indicata. Può scegliere il modello anche nelle stesse impostazioni.
- Persiano e arabo: il modello vocale standard fa molti errori in queste lingue. StarkLLM lo dice prima della prima dettatura e ne propone uno migliore. Su un PC potente è il modello grande: fa meno errori degli altri, ma la trascrizione richiede più tempo. Con il modello medio, in persiano restano molti errori.

## Trovare qualcosa in una chat {#find}

Prema `Ctrl+F` e scriva una parola in **Cerca in questa chat**. La ricerca riguarda le Sue domande e le risposte; le frecce portano al **Risultato successivo** e al **Risultato precedente**, ed `Esc` chiude la ricerca.

Se ha fatto scorrere la chat verso l'alto, **Vai al più recente** La riporta alla fine.

Non deve aspettare una risposta lunga: nell'app desktop, un breve avviso del Suo computer Le dice quando è pronta una risposta che ha richiesto più di 10 secondi, se StarkLLM non è in primo piano. Non mostra né la Sua domanda né la risposta. Può disattivarlo con **Avvisami quando una risposta è pronta** in **Impostazioni** > **Risposte e modello di IA**.

## Opzioni per la Sua domanda {#options}

Il pulsante **+** nella casella dei messaggi offre **Aggiungi un file**, **Aggiungi un’immagine** e **Aggiungi un modello di prompt**. Può anche trascinare file sulla finestra o incollare uno screenshot nella casella. Un'immagine viene passata a un modello visivo su questo PC.

Due piccoli interruttori nella casella dei messaggi scelgono da dove viene la risposta:

- **Base di conoscenza**: cerca anche nelle cartelle della Sua base di conoscenza. Quando è attiva, una piccola rotella accanto mostra in quali cartelle si cerca e Le permette di sceglierle. Veda [Aree di lavoro](help:workspaces#folders).
- **Ricerca web**: la Sua domanda viene inviata a DuckDuckGo (oppure, se non risponde, a Startpage, Mojeek o Wikipedia). La ricerca web e le attività web sono disattivate mentre l'interruttore della privacy è su **Offline** o **Riservato**. Veda [Interruttore della privacy](help:privacy#levels). Gli utenti esperti possono usare [la propria chiave di un servizio di ricerca](help:models#web-search-key).

In **Modalità**, il menu **+** offre anche dei modi di lavorare. Una modalità attiva appare come un'etichetta colorata nella casella dei messaggi; la sua **x** la disattiva:

- **Attività web** e **Terminale**: nell'app desktop su Windows, StarkLLM lavora sui siti web nel proprio browser oppure in una cartella di progetto scelta da Lei. Le chiede conferma prima di acquistare, prenotare o inviare qualcosa, e prima di ogni comando o modifica a un file. Il **Terminale** compare nel menu solo dopo aver attivato **Mostra il terminale nel menu +** in **Impostazioni** > **Privacy e permessi**. Veda [Attività web](help:web-tasks#start).
- **Confronta modelli**: fa la stessa domanda a un secondo modello su questo PC. Poi sceglie **Tieni la prima risposta** o **Tieni la seconda risposta**.

Se nelle Impostazioni è scelto un fornitore cloud, un avviso indica quale servizio riceve la Sua domanda.

## Aprire o leggere una pagina web {#open-page}

Scriva per esempio «Apri starkllm.com» o «Cosa dice starkllm.com?», anche a voce («stark l l m punto com»).

1. La chat mostra l'indirizzo e il pulsante **Apri starkllm.com**. Per una domanda sul contenuto c'è anche **Leggi starkllm.com e rispondi**.
2. Non si apre, legge o invia nulla prima del Suo clic. Su Windows la pagina si apre nella finestra del browser di StarkLLM, su un Mac nel Suo browser abituale.
3. Quando la pagina è aperta nella finestra di StarkLLM, **Usa questa pagina per la risposta** risponde alla Sua domanda in base a ciò che mostra la finestra.

Se una ricerca web non trova nulla, **Cerca nel browser** apre la ricerca con la Sua domanda. Se il servizio di ricerca chiede se Lei è una persona, risponda lì.

StarkLLM non propone un indirizzo che compare in una lettera che sembra una truffa. In modalità **Offline** e **Riservato** non si apre nessuna pagina.

## Domande a margine {#side-question}

Una domanda a margine Le permette di chiedere qualcosa su un passaggio senza modificare la chat.

1. Selezioni del testo in una risposta o in un documento aperto.
2. Prema **Chiedi su questo**, che compare sotto la selezione. Può anche premere il pulsante **Domande a margine** sopra la chat.
3. Scriva una breve domanda e prema `Enter`.

La risposta viene data su questo PC in base al testo selezionato e alla chat sullo schermo; i Suoi documenti non vengono cercati di nuovo. Le domande a margine vengono conservate con la chat e StarkLLM ne viene a conoscenza con il Suo prossimo messaggio. Prema `Esc` per chiudere il pannello.

> **Nota:** Le risposte sono generate dall'IA e possono contenere errori. Verifichi i dettagli importanti nel documento originale.

## Chat temporanea {#temporary-chat}

StarkLLM conserva una chat temporanea solo finché è aperta. La usi per una domanda che non deve lasciare nulla nell'elenco delle chat o nella memoria.

1. Apra una chat nuova e vuota. Nella pagina iniziale attivi **Chat temporanea**. Una chat che contiene già messaggi non può essere cambiata.
2. Faccia la domanda come al solito. Una nota sopra la chat dice: "Chat temporanea: non salvata, non ricordata. Scompare quando viene chiusa."

Finché è aperta, la chat non compare nell'elenco delle chat, nella ricerca, nella dashboard né in **Consulta le chat precedenti**. Non usa la memoria e nulla di essa diventa una voce della memoria o un suggerimento. Non fa nemmeno parte di un backup. Se un'attività web di questa chat apre pagine web, queste non vengono scritte nella cronologia del browser di StarkLLM.

La chat si chiude quando apre un'altra chat, ne inizia una nuova, cambia area di lavoro o chiude la finestra. Allora StarkLLM elimina definitivamente la chat con i suoi messaggi e le sue domande a margine. Non finisce nel cestino e non può essere recuperata; neanche il testo che ha scritto ma non inviato viene conservato. L'eventuale attività web termina. Se StarkLLM è stato chiuso bruscamente, la chat viene rimossa al prossimo avvio di StarkLLM. Una chat temporanea non può essere continuata in una nuova chat.

> **Nota:** "Temporanea" riguarda solo ciò che StarkLLM conserva di questa chat su questo computer. La domanda riceve risposta come in ogni altra chat: se nelle impostazioni ha scelto un servizio online, la domanda viene inviata a quel servizio. Copi ciò che vuole tenere prima di chiudere la chat.
