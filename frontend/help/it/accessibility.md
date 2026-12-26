---
title: Tastiera, lettore di schermo e colori
summary: Usare StarkLLM solo con la tastiera, con un lettore di schermo e con alto contrasto: che cosa fa l'app per Lei.
keywords: accessibilità, tastiera, lettore di schermo, NVDA, Narrator, VoiceOver, tab, focus, alto contrasto, contrasto, dimensione del testo
---

StarkLLM si può usare senza mouse e con un lettore di schermo. Questa pagina dice che cosa aspettarsi. I tasti sono elencati in [Ricerca e scorciatoie da tastiera](help:search#shortcuts). Non tutti i lettori di schermo e non tutte le configurazioni sono stati provati: se qualcosa Le risulta difficile, ce lo dica ([Inviare una domanda o un suggerimento](help:support#support)).

## Solo con la tastiera {#keyboard}

- `Tab` e `Shift+Tab` scorrono i pulsanti e i campi. Quello che ha il focus è evidenziato da un contorno.
- Una finestra resta davanti finché è aperta: `Tab` non ne esce. `Esc` chiude solo la finestra in primo piano, e il focus torna al pulsante che ha usato.
- Mentre si registra una riunione, `Esc` non fa nulla: la registrazione continua, e il registratore e la finestra Documenti sotto restano aperti. Metta in pausa o interrompa con i pulsanti del registratore.
- In **Cerca ovunque** (`Ctrl+K`), `Enter` su un risultato raggiunto con `Tab` apre quel risultato.
- Dopo aver rinominato, spostato, segnato come fatta o buttato una chat o una lettera, il focus passa a quella riga o a quella vicina, così può proseguire da lì.
- Quando un'attività web Le pone una domanda, la domanda riceve il focus (non uno dei suoi pulsanti, perché un `Enter` destinato alla casella del messaggio non risponda per errore). Dopo la Sua risposta, il focus passa alla casella del messaggio. `Esc` annulla la modifica di un messaggio inviato.
- In una finestra stretta il menu laterale si apre dal pulsante del menu; quando sceglie una pagina o una chat, il focus torna a quel pulsante.
- Per parlare con la tastiera, prema `Ctrl+Shift+Space` per aprire **Parla** (vedi [Parla](help:talk#start)); tenga premuta la barra spaziatrice su **Tieni premuto per parlare**, prema `Enter` una volta per iniziare e un'altra per inviare, oppure attivi **Tocca per iniziare e finire**. `Esc` ferma, e un secondo `Esc` chiude il pannello. Con **Conferma sempre prima di inviare** il focus va su **Invia**: `Enter` invia, `Esc` annulla.

## Con un lettore di schermo {#screen-reader}

- Una nuova risposta viene letta una volta, quando è finita, non parola per parola mentre viene scritta. Un avvio lento (il modello si carica, i messaggi più vecchi vengono riassunti) viene annunciato una volta.
- Una risposta porta con sé la propria lingua e direzione: una risposta in persiano in una finestra in italiano viene letta in persiano. I nomi nelle liste delle lingue sono letti nella loro lingua.
- Mentre registra la Sua voce, al lettore di schermo viene detto una volta che StarkLLM ascolta; l'orologio che conta i secondi viene solo mostrato, non letto.
- I pulsanti nelle liste di chat, lettere e scadenze sono descritti dal titolo della loro riga, così sente a quale riga appartiene un pulsante.
- Ogni campo ha un'etichetta, anche il campo della password quando aggiunge un account di posta. In **Chiedi a Lucy**, la casella della risposta resta silenziosa mentre la risposta viene scritta, e la risposta finita viene letta una volta.

## Colori, contrasto e dimensione {#contrast}

- I campi di testo, le liste e le caselle di ricerca hanno un bordo che si distingue dalla pagina in ogni tema, e le parole di avviso color ambra sono abbastanza scure da essere lette su ogni superficie.
- In una finestra stretta, i pannelli si adattano alla larghezza. Una tabella larga in una risposta scorre dentro il proprio riquadro, non la pagina.
- La dimensione del testo e il tema sono spiegati in [Temi e dimensione del testo](help:appearance#themes). Una riga in persiano o in arabo mantiene il proprio ordine, anche con le date.
- Con l'alto contrasto di Windows, gli interruttori mantengono i propri colori, così il cursore e lo stato "attivo" restano visibili.
