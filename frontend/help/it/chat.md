---
title: Chat
summary: Faccia domande sulle Sue lettere e sui Suoi documenti, usi le opzioni della casella dei messaggi e ponga domande a margine.
keywords: chat, chiedere, domanda, risposta, messaggio, inviare, voce, microfono, immagine, fonti, esportare, riassumere, confrontare modelli, ricerca web, domanda a margine, ricordare
---

Faccia domande a StarkLLM sui Suoi documenti con parole Sue. Ogni chat appartiene a un'area di lavoro e ne usa i documenti.

## Fare una domanda {#ask}

1. Clicchi su **Chat** nella barra laterale. Una nuova chat mostra suggerimenti come **Cosa mi chiede questa lettera?**. Ne clicchi uno oppure scriva la Sua domanda.
2. Scriva nella casella **Scriva a StarkLLM o trascini qui un file...** e prema `Enter` per inviare. `Shift+Enter` o `Ctrl+Enter` va a capo.
3. Per parlare invece di scrivere, prema il microfono (**Registra messaggio vocale**), parli e poi prema **Ferma**. Le Sue parole vengono trascritte nella casella su questo computer.
4. Mentre una risposta viene scritta, prema **Interrompi generazione** per fermarla.

Se una risposta richiede troppo tempo su questo computer, non va persa: quello che era già scritto resta, e StarkLLM dice nella Sua lingua che il computer era troppo lento. Faccia allora una domanda più breve o più semplice, oppure prema **Apri l'hub dei modelli StarkLLM** e scelga un modello più veloce.

Sotto una risposta, **Documenti** o **Base di conoscenza** indica i file usati. Ci clicchi sopra per vedere i passaggi e aprire la pagina. Con i pulsanti sotto un messaggio può usare **Copia negli appunti**, **Modifica messaggio**, **Rigenera risposta**, **Ricorda questo**, **Riproduci audio** o **Salva questa risposta come Word o PDF**.

**Riproduci audio** legge la risposta nella lingua in cui è scritta. Se questo computer non ha una voce per quella lingua, StarkLLM lo dice sotto la risposta e, se ce n'è una, la propone con la sua dimensione. Tutte le voci sono in **Impostazioni** > **Aspetto e lingua** > **Lingue**; lì può anche rimuoverle.

Le date e i giorni della settimana in una risposta vengono controllati: se il modello di IA indica una data di scadenza o un giorno della settimana sbagliati, StarkLLM aggiunge una riga con quello corretto. Quando Lei chiede se deve pagare una lettera o un messaggio di testo incollato che mostra segni di truffa, la risposta inizia con l'avvertimento e non ripete il numero di conto né il beneficiario che vi compaiono. Quando Lei fa una domanda su un documento che mostra segni di truffa, per esempio se inserire i dati della Sua carta nella sua pagina, la risposta non Le consiglia di fare ciò che il documento chiede: StarkLLM mette un avvertimento al posto di un tale consiglio.

C'è un contratto tra i Suoi documenti? Allora può chiedere: «Entro quando posso dare disdetta?» Se il contratto richiede la disdetta un certo tempo prima della fine, StarkLLM conta all'indietro dalla data di fine scritta nel contratto, non da oggi. Se il contratto non indica una data di fine chiara, StarkLLM non calcola alcun giorno: in tal caso controlli Lei il contratto.

Se una risposta scrive un giorno nel calendario persiano e in quello gregoriano, i due indicano lo stesso giorno. Quando il giorno gregoriano viene dai Suoi documenti, dal Suo messaggio o da una data che StarkLLM ha calcolato per questa domanda, accanto compare il giorno persiano che gli corrisponde; la data gregoriana resta com'è. Quando il giorno persiano viene dai Suoi messaggi o documenti e quello gregoriano accanto è un altro giorno, StarkLLM omette la data gregoriana.

StarkLLM calcola le date da solo e non lo lascia al modello di IA: i giorni tra due date, i giorni che mancano a una data, un termine come «entro 14 giorni dal ricevimento», i giorni lavorativi e le date del calendario persiano. Non conosce i giorni festivi, che quindi contano come giorni lavorativi. Controlli una data importante sulla lettera.

Sopra la conversazione trova **Domande a margine**, **Riassumi questa chat** ed **Esporta chat**. Passi con il puntatore su uno di questi pulsanti, o lo raggiunga con `Tab`, per leggere che cosa fa. Per rinominare, fissare, spostare o eliminare una chat, ci passi sopra con il puntatore nella barra laterale.

Anche i pulsanti della casella dei messaggi si spiegano da soli: passi con il puntatore su uno di essi, lo raggiunga con `Tab` o, su uno schermo tattile, lo tenga premuto a lungo, e un breve testo dice che cosa fa.

Sotto la casella del messaggio una riga ricorda sempre che le risposte vengono da un'IA e possono contenere errori.

Da tre domande in poi, accanto alla conversazione ci sono piccoli punti, uno per ogni domanda. Punti il mouse su un punto per vedere la domanda e l’inizio della risposta, e faccia clic per andarci. Il pulsante sopra i punti, **Domande di questa chat**, apre un elenco di tutte le domande con una ricerca. In una finestra stretta si vede solo questo pulsante.

## Dettare {#dictation}

La prima volta StarkLLM scarica un modello vocale, una sola volta (circa 150 MB), e mostra l'avanzamento. Dopo, le Sue parole restano su questo computer e internet non serve più. Il modello si avvia mentre Lei sta ancora parlando.

- Prima della prima dettatura StarkLLM Le chiede una sola volta quali lingue parla. Le lingue dell'app, di questo computer con le sue tastiere e delle Sue ultime chat sono già selezionate; basta un clic. Può cambiare la scelta in **Impostazioni** > **Aspetto e lingua** > **Lingue**, alla voce **Lingue che parlo**. Se sono più di una, dopo ogni dettatura dei pulsanti propongono la stessa registrazione nelle altre.
- I nomi dell'area di lavoro aperta e dei suoi documenti aiutano a scrivere bene i nomi. Restano su questo computer.
- Su un computer abbastanza veloce StarkLLM può proporre un modello vocale più grande, che fa meno errori. Viene scaricato solo se Lei accetta; la dimensione è indicata. Può scegliere il modello anche nelle stesse impostazioni.
- Persiano, arabo e hindi: il modello vocale standard fa molti errori in queste lingue. StarkLLM lo dice prima della prima dettatura e ne propone uno migliore. Su un computer potente è il modello grande: fa meno errori degli altri, ma la trascrizione richiede più tempo. Con il modello medio, in persiano restano molti errori.

## Trovare qualcosa in una chat {#find}

Prema `Ctrl+F` e scriva una parola in **Cerca in questa chat**. La ricerca riguarda le Sue domande e le risposte; le frecce portano al **Risultato successivo** e al **Risultato precedente**, ed `Esc` chiude la ricerca.

Se ha fatto scorrere la chat verso l'alto, **Vai al più recente** La riporta alla fine.

Non deve aspettare una risposta lunga: nell'app desktop, un breve avviso del Suo computer Le dice quando è pronta una risposta che ha richiesto più di 10 secondi, se StarkLLM non è in primo piano. Non mostra né la Sua domanda né la risposta. Può disattivarlo con **Avvisami quando una risposta è pronta** in **Impostazioni** > **Risposte e modello di IA**.

## Opzioni per la Sua domanda {#options}

Il pulsante **+** nella casella dei messaggi offre **Aggiungi un file**, **Aggiungi un’immagine** e **Aggiungi un modello di prompt**. Può anche trascinare file sulla finestra o incollare uno screenshot nella casella. Un'immagine viene passata a un modello visivo su questo computer.

Due piccoli interruttori nella casella dei messaggi scelgono da dove viene la risposta:

- **Base di conoscenza**: cerca anche nelle cartelle della Sua base di conoscenza. Quando è attiva, una piccola rotella accanto mostra in quali cartelle si cerca e Le permette di sceglierle. Veda [Aree di lavoro](help:workspaces#folders).
- **Ricerca web**: la Sua domanda viene inviata a DuckDuckGo (oppure, se non risponde, a Startpage, Mojeek o Wikipedia). La ricerca web e le attività web sono disattivate mentre l'interruttore della privacy è su **Offline** o **Riservato**. Veda [Interruttore della privacy](help:privacy#levels). Gli utenti esperti possono usare [la propria chiave di un servizio di ricerca](help:models#web-search-key).

In **Modalità**, il menu **+** offre anche dei modi di lavorare. Una modalità attiva appare come un'etichetta colorata nella casella dei messaggi; la sua **x** la disattiva:

- **Attività web** e **Terminale**: nell'app desktop su Windows, StarkLLM lavora sui siti web nel proprio browser oppure in una cartella di progetto scelta da Lei. Le chiede conferma prima di prenotare o inviare qualcosa, e prima di ogni comando o modifica a un file. Pagare, comprare, fare bonifici e accedere sono sempre passi Suoi. Il **Terminale** compare nel menu solo dopo aver attivato **Mostra il terminale nel menu +** in **Impostazioni** > **Privacy e permessi**. Veda [Attività web](help:web-tasks#start).
- **Confronta modelli**: fa la stessa domanda a un secondo modello su questo computer. Poi sceglie **Tieni la prima risposta** o **Tieni la seconda risposta**.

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

La risposta viene data su questo computer in base al testo selezionato e alla chat sullo schermo; i Suoi documenti non vengono cercati di nuovo. Le domande a margine vengono conservate con la chat e StarkLLM ne viene a conoscenza con il Suo prossimo messaggio. Prema `Esc` per chiudere il pannello.

## Chat temporanea {#temporary}

Per una domanda che nulla deve conservare, per esempio su debiti o salute, usi una chat temporanea.

1. Apra una nuova chat ancora vuota. Va bene anche la pagina iniziale vuota di un’area di lavoro: crea una nuova chat temporanea.
2. Attivi **Chat temporanea**. Il suo suggerimento dice: «Attiva per una chat che non viene salvata e scompare quando viene chiusa.»
3. Faccia le Sue domande. Una nota sopra la chat dice: «Chat temporanea: non salvata, non ricordata. Scompare quando viene chiusa.»

La scelga prima della prima domanda: una volta fatta una domanda, la chat resta quella che è. Una chat temporanea non compare nell’elenco delle chat, nella ricerca, nella dashboard né in **Consulta le chat precedenti**. Non legge né scrive la memoria e **Ricorda questo** non viene offerto.

Quando la chiude (apre un’altra chat, preme **+**, cambia area di lavoro, oppure chiude o ricarica la finestra), la chat, i suoi messaggi e le sue domande a margine vengono rimossi per sempre, come anche il testo scritto ma non inviato. Non va nel **Cestino**. Se la finestra è stata chiusa di colpo, la chat viene rimossa al prossimo avvio di StarkLLM.

Finché la chat è aperta, i suoi messaggi stanno su questo computer solo perché StarkLLM possa rispondere; i backup non contengono mai una chat temporanea. Un’attività web avviata da una chat temporanea non lascia nessuna pagina nella cronologia della finestra del browser, e chiudendo la chat l’attività termina.

## Tornare indietro in una chat {#rewind}

Sotto ogni domanda e ogni risposta intera c’è un menu, «Tornare indietro o iniziare una nuova chat da qui», con due scelte.

- **Tornare fino a qui**: i messaggi successivi lasciano la chat. Per una domanda se ne va anche la domanda e il suo testo torna nel campo di scrittura, così può modificarlo. Nulla va perso: i messaggi rimossi passano, come chat a parte, nel **Cestino**.
- **Nuova chat da qui**: una nuova chat nella stessa area di lavoro e cartella, con copie dei messaggi fin qui, con le loro fonti, e delle domande a margine e dei messaggi fissati tra di essi. Il suo titolo è «… (copia)». La vecchia chat resta com’è.

Dopo il ritorno indietro la chat mostra la nota «Qui sono stati tolti dei messaggi. Sono nel cestino.» con il pulsante **Recuperarli**. Se nel frattempo ha fatto una nuova domanda, la nota dice «La chat è andata avanti nel frattempo. I messaggi tolti sono nel cestino.» Allora può ripristinarli dal **Cestino** come chat a parte oppure eliminarli per sempre.

Ciò che apparteneva ai messaggi rimossi (domande a margine, messaggi fissati, suggerimenti per la memoria) se ne va con loro e torna con loro. **Consulta le chat precedenti** non trova mai la parte rimossa.

## Password e numeri di carta {#secrets}

Prima che un messaggio venga inviato, StarkLLM guarda ciò che ha scritto. Se sembra una password, un PIN, un codice o un numero di carta, una finestra mostra «Sembra una password, un PIN o un codice». StarkLLM non ne ha bisogno nella chat: ciò che invia qui va al modello di IA e viene salvato con la chat. Se un sito web lo chiede, lo scriva solo nella finestra del sito web. Prema **Modifica il messaggio** per tornare alla casella, oppure **Invia comunque** per inviarlo.

Un numero di conto bancario (IBAN) non blocca un messaggio, perché spesso si chiede di quello stampato su una bolletta, ma StarkLLM non lo conserva mai nella memoria. Il controllo non può trovare ogni segreto, quindi guardi il messaggio prima di inviarlo.

Sotto la casella del messaggio una riga dice: «Sta parlando con un'IA, non con una persona. Le risposte possono contenere errori.»

> **Nota:** Le risposte sono generate dall'IA e possono contenere errori. Verifichi i dettagli importanti nel documento originale.
