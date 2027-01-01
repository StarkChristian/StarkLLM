---
title: Parla
summary: Parli con StarkLLM e ascolti la risposta. La voce è una voce computerizzata e funziona sul Suo computer.
keywords: parla, voce, microfono, lettura ad alta voce, risposta ad alta voce, voce computerizzata, interrompere, toccare, barra spaziatrice, invia quando smetto di parlare, senza mani, leggi il resto
---

Con **Parla** Lei parla con StarkLLM e ascolta la risposta. Lei dice ciò che vuole, StarkLLM lo trascrive, risponde nella chat e legge la risposta ad alta voce mentre viene scritta. La conversazione viene salvata come una chat digitata.

## Fare una conversazione {#start}

1. Apra una chat e clicchi su **Parla** (l'icona delle onde sonore sotto la casella dei messaggi). Il pannello Parla si apre sopra la casella dei messaggi.
2. Tenga premuto **Tieni premuto per parlare**, oppure la barra spaziatrice finché il pulsante è selezionato, e parli. Il pannello indica che sta ascoltando. Rilasci quando ha finito; una pressione troppo breve viene ignorata. Premere `Enter` sul pulsante, o fare clic con un lettore di schermo, funziona come un tocco: la prima volta inizia, la seconda invia. Finché il microfono è aperto, il lettore di schermo resta in silenzio, così il microfono non lo sente.
3. StarkLLM trascrive ciò che ha detto, lo invia e risponde. La risposta compare nella chat e viene letta ad alta voce.

Può aprire Parla anche con `Ctrl+Shift+Space`. Su un Mac, usi `Cmd` invece di `Ctrl`. Se Parla è già aperto, il tasto riporta il focus su **Tieni premuto per parlare**. Il tasto è elencato in [Ricerca e scorciatoie da tastiera](help:search#shortcuts) come «Parla con StarkLLM».

Prima dell'invio, StarkLLM Le mostra ciò che ha scritto: «Invio tra un attimo: …» con **Annulla**. Dopo circa un secondo e mezzo il testo viene inviato. Prema **Annulla** o `Esc` per fermarlo: non viene inviato nulla e il pannello dice «Non inviato.» Anche se preme di nuovo il pulsante per parlare, il testo viene scartato. Se una risposta è ancora in scrittura, non viene inviato nulla nemmeno allora: chieda di nuovo quando è finita.

Un turno può durare fino a due minuti. Con **Mostra le parole mentre parlo** vede le Sue parole mentre parla; quando smette, l'intera registrazione viene trascritta ancora una volta e questo testo viene inviato. Dopo 120 secondi il turno finisce da solo, come se avesse rilasciato (o toccato), e ciò che ha detto viene inviato. Se la scrittura è più lenta del Suo parlare, il pannello dice "La trascrizione è più lenta di quanto parla…".

## Scegliere come funziona {#options}

Le opzioni sono dietro l'ingranaggio **Impostazioni della conversazione vocale** sulla barra di Parla, e anche in **Impostazioni** > **Aspetto e lingua** > **Lingue**:

- **Tocca per iniziare e finire**: tocchi una volta per iniziare e una volta per inviare, invece di tenere premuto. È utile se non può tenere premuto un tasto.
- **Invia quando smetto di parlare**: disattivata in modo predefinito, e funziona solo insieme a **Tocca per iniziare e finire**. Quando è attiva, StarkLLM invia il messaggio appena sente che ha finito, senza un secondo tocco. StarkLLM aspetta circa 1,2 secondi di silenzio prima di inviare, così un breve respiro non termina il turno. La lasci disattivata se Le piace fare pause mentre pensa: allora decide Lei quando inviare. Se tiene premuto il pulsante, rilasciarlo termina sempre il turno.
- **Leggi le risposte ad alta voce**: attiva in modo predefinito. La disattivi per avere le risposte solo come testo.
- **Interrompere parlando**: permette di fermare la voce parlando. Usi le cuffie: senza, la voce può interrompersi da sola. È attiva in modo predefinito solo dove il computer può evitare che la voce senta se stessa. Mentre la voce parla, StarkLLM tiene aperto il microfono per sentire che Lei inizia a parlare, e il pannello mostra "Microfono acceso". Quando parla sopra la voce, il turno finisce da solo dopo circa 1,2 secondi di silenzio, perché non c'è un pulsante da rilasciare. Viene misurato solo il volume, e gli ultimi 3 secondi di suono restano in memoria perché le Sue prime parole non vadano perse quando interrompe. Restano solo mentre Parla ascolta, non vengono mai salvati e vengono eliminati dopo ogni turno. Nulla viene trascritto finché non parla.
- **Conferma sempre prima di inviare**: disattivata per impostazione predefinita. Quando è attiva, il testo non viene inviato dopo un attimo. Il pannello chiede «È corretto? …» e aspetta finché Lei non preme **Invia**; il focus è già su **Invia**, quindi `Enter` lo invia. **Annulla** o `Esc` lo scarta.
- **Mostra le parole mentre parlo**: la stessa impostazione di quando [detta](help:chat#dictation).

## Sa sempre che è un computer {#computer-voice}

La voce di StarkLLM è una voce computerizzata, e Parla lo dice:

- Quando inizia una sessione, la voce dice: «Salve, qui parla StarkLLM. Sono una voce di IA, non una persona. Funziono sul Suo computer.»
- Il pannello scrive per tutta la sessione: «Sta parlando con un programma per computer (IA), non con una persona. La Sua voce resta su questo computer.» Se un servizio di IA su internet può produrre le risposte (quello scelto nelle Impostazioni, un modello cloud o un modello di cui StarkLLM non sa dove viene eseguito), la voce dice all'inizio che le risposte arrivano da un servizio di IA online. Ogni volta che le Sue parole possono raggiungere un luogo su internet, il pannello aggiunge "Le Sue parole vengono inviate a: …. Le risposte arrivano da lì." ed elenca ciascuno di questi luoghi: il servizio online, "un servizio di ricerca web" quando la **Ricerca web** è attiva, "i siti dell’attività web", "gli strumenti che ha collegato" oppure "un servizio di IA che potrebbe essere online" dove StarkLLM non può saperlo.
- **Voce computerizzata** viene mostrato ogni volta che parla la voce di StarkLLM.
- Dopo una pausa di circa dieci minuti, o dopo che la finestra è stata in secondo piano, StarkLLM dice e scrive «Qui parla ancora StarkLLM, un programma per computer.» prima di parlare di nuovo.
- Se chiede se sta parlando con una persona, StarkLLM è impostato per rispondere sinceramente: è un programma per computer.

Questi avvisi non si possono disattivare.

## Fermare {#stop}

- Prema `Esc` per fermare ciò che sta succedendo: ascoltare, pensare o parlare. Prema `Esc` ancora una volta, o clicchi sulla **x**, per chiudere il pannello.
- Mentre la voce parla, prema il pulsante (**Interrompi e parla**) per fermarla e parlare subito. Con **Interrompere parlando** basta anche parlare.
- Nella modalità a tocco, **Ferma e invia** termina il turno.
- Anche passare a un'altra chat ferma Parla.

## Che cosa resta sul Suo computer {#privacy}

- La Sua voce viene trascritta su questo computer e non viene conservata. Il modello vocale e la voce funzionano su questo computer.
- Le parole che ha detto sono testo nella chat, come un messaggio digitato. Vanno dove andrebbe un messaggio digitato: al modello che ha scelto e, se nelle Impostazioni ha scelto un provider cloud, a quel servizio. Un avviso dice quale. Quando la **Ricerca web** è attiva, la domanda va al servizio di ricerca; con un'attività web o strumenti collegati può raggiungere anche i loro siti e strumenti. Il pannello nomina ciascuno di questi luoghi.
- Se il modello vocale fa molti errori nella Sua lingua, il pannello lo dice prima che Lei parli la prima volta e propone un modello migliore: prema **Scarica**. Viene scaricato solo se Lei è d'accordo, e il pannello mostra a che punto è. In [Dettare](help:chat#dictation) trova di più. Se per la Sua lingua non c'è ancora una voce, la risposta viene solo scritta.
- Il modello vocale e la voce vengono scaricati solo se Lei è d'accordo, e ogni file viene controllato prima dell'uso.

## Come viene letta la risposta {#reading}

StarkLLM legge la stessa risposta che è scritta nella chat. Non la accorcia e non la fa ridire al modello di IA con altre parole. La risposta che sente ha quindi gli stessi dati della risposta che vede.

- Importi, date, numeri di riferimento e numeri di telefono vengono letti esattamente come sono scritti nella risposta.
- Un numero di conto (IBAN) viene letto a gruppi di quattro, così può annotarlo.
- Una tabella viene letta riga per riga: prima la prima colonna, poi ogni valore con il nome della sua colonna.
- Gli elenchi vengono letti come frasi, senza i segni di formattazione.
- I link e il codice di programma non vengono letti. Restano nella chat.

Una risposta lunga viene letta fino a un buon punto per fermarsi. Poi StarkLLM chiede **Vuole che legga il resto?** e il pannello mostra **Leggi il resto**. Lo prema per sentire il resto della risposta. Per chiedere altro, tenga invece premuto il pulsante. La risposta intera è sempre scritta nella chat.

StarkLLM usa la propria voce per la lingua della risposta quando quella voce è su questo computer, altrimenti la voce del computer. Se non c’è una voce per quella lingua, la risposta resta scritta e il pannello lo dice. Può aggiungere voci in **Impostazioni** > **Aspetto e lingua** > **Lingue**.

## Se qualcosa non funziona {#problems}

- Il pannello dice che StarkLLM non può usare il microfono: consenta il microfono a StarkLLM nelle impostazioni di Windows (Privacy > Microfono) o nelle Impostazioni di Sistema del Mac (Privacy e sicurezza > Microfono).
- Non è stato trovato nessun microfono: colleghi un microfono e riprovi.
- Non si è sentito nulla: parli un po’ più vicino al microfono.
- Impossibile avviare il microfono: forse lo sta usando un altro programma. Chiuda quel programma, poi riprovi. Se lascia il pulsante troppo presto, il pannello lo dice: tenga premuto il pulsante mentre parla.
- Il modello vocale non è ancora su questo computer: viene scaricato una volta, la prima volta che parla mentre StarkLLM può andare online.
- Una risposta è ancora in scrittura: aspetti che sia finita, poi chieda di nuovo.
- Non è arrivata nessuna risposta: riprovi.
