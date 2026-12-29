---
title: Parla
summary: Faccia la sua domanda a voce e ascolti la risposta, con ogni importo, data e numero di conto letti come sono scritti.
keywords: parlare, voce, microfono, ascoltare, sentire, leggere ad alta voce, conversazione, cuffie, mani libere, leggi il resto
---

Nella modalità Parla lei fa la domanda con la voce e StarkLLM le legge la risposta. È la stessa risposta che riceverebbe scrivendo, e viene salvata nella chat come una domanda scritta.

## Iniziare a parlare {#start}

1. Apra una chat e prema **Parla** nella casella del messaggio, oppure prema `Ctrl+Maiusc+Spazio` (sul Mac `Cmd+Maiusc+Spazio`) da qualsiasi punto della finestra.
2. Tenga premuto **Tieni premuto per parlare** (o la barra spaziatrice) e dica la sua domanda. Il pulsante mostra allora **Rilasci per inviare**.
3. Rilasci. Le sue parole vengono scritte su questo computer e mostrate per un momento prima di essere inviate. Prema **Annulla** o `Esc` se non sono quello che intendeva.
4. StarkLLM risponde nella chat e le legge la risposta.

Per la domanda successiva tenga di nuovo premuto il pulsante. Se lo tiene premuto mentre la risposta viene letta, la voce si ferma: il pulsante mostra allora **Interrompi e parla**. `Esc` ferma quello che sta succedendo. Quando non succede nulla, `Esc` o **Chiudi** chiude la modalità Parla.

## Le scelte nel pannello {#options}

- **Tocca per iniziare e finire**: prema una volta per iniziare e una seconda volta per inviare, invece di tenere premuto il pulsante.
- **Invia quando smetto di parlare**: solo con **Tocca per iniziare e finire**. La domanda viene inviata quando lei fa una pausa.
- **Conferma sempre prima di inviare**: le sue parole aspettano nel pannello finché non preme **Invia**.
- **Leggi le risposte ad alta voce**: lo disattivi per ricevere le risposte solo come testo.
- **Interrompere parlando**: se parla mentre la risposta viene letta, la voce si ferma. Per questo usi le cuffie. Senza cuffie il microfono può sentire la voce stessa e fermare la risposta.
- **Mostra le parole mentre parlo**: le sue parole compaiono nel pannello mentre sta ancora parlando.

## Come viene letta la risposta {#reading}

StarkLLM legge la stessa risposta che è scritta nella chat. Non la accorcia e non la fa ridire al modello di IA con altre parole. La risposta che sente ha quindi gli stessi dati della risposta che vede.

- Importi, date, numeri di riferimento e numeri di telefono vengono letti esattamente come sono scritti nella risposta.
- Un numero di conto (IBAN) viene letto a gruppi di quattro, così può annotarlo.
- Una tabella viene letta riga per riga: prima la prima colonna, poi ogni valore con il nome della sua colonna.
- Gli elenchi vengono letti come frasi, senza i segni di formattazione.
- I link e il codice di programma non vengono letti. Restano nella chat.

Una risposta lunga viene letta fino a un buon punto per fermarsi. Poi StarkLLM chiede **Vuole che legga il resto?** e il pannello mostra **Leggi il resto**. Lo prema per sentire il resto della risposta. Per chiedere altro, tenga invece premuto il pulsante. La risposta intera è sempre scritta nella chat.

StarkLLM usa la propria voce per la lingua della risposta quando quella voce è su questo computer, altrimenti la voce del computer. Se non c’è una voce per quella lingua, la risposta resta scritta e il pannello lo dice. Può aggiungere voci in **Impostazioni** > **Aspetto e lingua** > **Lingue**.

## La sua voce e l’avviso sull’IA {#privacy}

La sua voce viene scritta su questo computer e non viene conservata. La conversazione viene salvata come una chat scritta. Quando inizia a parlare, StarkLLM dice che sta parlando con un’IA e non con una persona. Quando le sue parole possono lasciare questo computer, per esempio verso un servizio di IA online, un servizio di ricerca sul web o strumenti che ha collegato, il pannello lo dice.

## Se qualcosa non funziona {#problems}

- Il pannello dice che StarkLLM non può usare il microfono: consenta il microfono a StarkLLM nelle impostazioni di Windows (Privacy > Microfono) o nelle Impostazioni di Sistema del Mac (Privacy e sicurezza > Microfono).
- Non è stato trovato nessun microfono: colleghi un microfono e riprovi.
- Non si è sentito nulla: parli un po’ più vicino al microfono.
- Il modello vocale non è ancora su questo computer: viene scaricato una volta, la prima volta che parla mentre StarkLLM può andare online.
- Una risposta è ancora in scrittura: aspetti che sia finita, poi chieda di nuovo.
- Non è arrivata nessuna risposta: riprovi.
