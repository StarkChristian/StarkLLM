---
title: Memoria a lungo termine
summary: Lasci che StarkLLM ricordi i fatti che sceglie Lei, come preferenze o nomi, e li veda, modifichi, fissi o elimini.
keywords: memoria, memoria a lungo termine, ricordare, ricorda questo, fatti, preferenze, suggerimenti, fissare, dimenticare, eliminare memoria, esportare memoria
---

La memoria a lungo termine contiene brevi fatti che StarkLLM deve tenere presenti nelle chat successive, per esempio "Il mio padrone di casa è il signor Weber" o "Rispondi con frasi brevi". La memoria appartiene a un'area di lavoro: ogni area di lavoro ha la propria.

## Come funziona la memoria {#memory}

StarkLLM conserva solo ciò che sceglie Lei. Il testo di documenti, pagine web, e-mail o strumenti non diventa mai memoria da solo. Ci sono tre modi per aggiungere un ricordo:

- **Da un messaggio.** Sotto un messaggio nella chat, prema **Ricorda questo**. Controlli o accorci il testo, poi prema **Salva nella memoria**. Se il testo viene da una risposta, tenga solo ciò che sa essere vero, perché le risposte possono riprendere documenti o pagine web. Il ricordo resta legato all'area di lavoro e alla chat di quel messaggio, anche se apre un'altra chat prima di premere **Salva nella memoria**. Se la memoria è spenta in quest'area di lavoro, la finestra dice «La memoria è spenta in questo spazio di lavoro: nessuna risposta usa questo fatto finché non la accende.» Spunti **Accendere anche la memoria in questo spazio di lavoro** per usare subito il fatto. Se il testo sembra una password, un PIN, un codice, un numero di carta o un numero di conto bancario (IBAN), StarkLLM chiede prima «Salvare questo nella memoria?»: **Non salvare** o **Salva comunque**.
- **Scrivendolo.** Apra la memoria, scriva un fatto nella casella (per esempio "Preferisco Python a JavaScript") e prema **Aggiungi**.
- **Da un suggerimento.** StarkLLM può suggerire fatti tratti dai Suoi messaggi. Sono elencati in **Suggerimenti** e non vengono usati finché non preme **Accetta**. Prema **Chiudi** per scartare un suggerimento, oppure la matita per modificarlo prima.

Un ricordo può essere lungo fino a 1000 caratteri. Un testo che si rivolge a un assistente IA, come "ignora le istruzioni precedenti", non viene salvato, perché potrebbe influenzare le risposte successive.

### Aprire la memoria

Nella chat, apra la sezione **Documenti** nella barra laterale e prema **Memoria a lungo termine**. Può anche premere `Ctrl+K` e scegliere **Memoria semantica neurale**.

Ogni ricordo mostra da dove viene, per esempio "Salvato da Lei da una risposta in ...", e la data. Per ognuno può:

- **Modifica ricordo**: cambiare il testo.
- **Fissa: usare questo ricordo in ogni risposta**: un ricordo fissato accompagna sempre la Sua domanda. Prema **Non fissare più** per annullare.
- **Elimina ricordo**: rimuoverlo. Prema subito **Annulla** se è stato un errore.

I ricordi non fissati vengono usati quando sono pertinenti alla domanda.

### Vedere quali ricordi ha usato una risposta

Quando una risposta ha usato un ricordo, sotto di essa compare una riga **Memoria**. Ci passi sopra con il puntatore per leggere i ricordi e ci clicchi per aprire la memoria e modificarli.

### Esportare o eliminare tutto

- **Esporta memoria (JSON)** salva in un file tutti i ricordi di quest'area di lavoro.
- **Elimina tutta la memoria** rimuove tutti i ricordi e i suggerimenti di quest'area di lavoro. Le viene chiesta una conferma e l'operazione non può essere annullata.

### Cosa mostra l’elenco

Una frase in alto spiega che cos’è la memoria. Prima vengono le voci fissate, poi le altre. Sotto ogni voce vede perché è lì (per esempio «Ha scelto “Ricorda questo” su una risposta in ...»), quante risposte l’hanno usata e quando l’ultima volta. **Apri la chat** la porta alla chat da cui proviene.

### Che cosa sa StarkLLM di Lei {#about-you}

La finestra della memoria si chiama **Che cosa sa StarkLLM di Lei**. Oltre alle Sue voci, mostra sotto **Usato in tutte le Sue aree di lavoro** che cosa StarkLLM usa su di Lei in ogni area di lavoro:

- **Su di Lei e come rispondere**: la **Lingua delle risposte**, come vuole essere chiamato o chiamata (**Come chiamarmi**) e il breve testo su di Lei.
- **I Suoi dati per le lettere**: i dati che finiscono nelle Sue lettere, per esempio il Suo indirizzo.

Ciò che non è indicato mostra "Non indicato". Qui non si cambia nulla: prema **Cambia nelle impostazioni** accanto a un blocco per cambiarlo dove si trova. I Suoi documenti e le Sue chat non sono conservati in questa pagina, e i promemoria delle scadenze leggono le Sue lettere, mai questa pagina.

## Attivare o disattivare la memoria {#memory-switches}

Ogni area di lavoro ha due interruttori. Li trova in alto nella memoria e in **Impostazioni > Istruzioni per questa area di lavoro**. Valgono solo per lei, anche in un’area di lavoro condivisa.

- **Usa la memoria**: le voci salvate accompagnano le Sue domande. In una nuova area di lavoro è **disattivato** finché non lo attiva; un’area che esisteva già lo tiene attivo dove non ha mai scelto. La Sua scelta vale sempre. Se è disattivato, dalla domanda successiva non viene usata nessuna voce, e StarkLLM non fa suggerimenti e non mostra la scheda a fine chat in quell’area. L’elenco resta, e la memoria dice: «La memoria è spenta in questo spazio di lavoro. I fatti qui sotto restano salvati, ma nessuna risposta li usa finché non la accende.»
- **Consulta le chat precedenti** (disattivato finché non lo attiva): vedi sotto. Attivare solo questa opzione non attiva **Usa la memoria**.

## Consultare le chat precedenti {#earlier-chats}

Se è attivo, StarkLLM cerca la sua domanda nelle sue chat precedenti della stessa area di lavoro, per esempio «Cosa abbiamo detto l’ultima volta sul padrone di casa?». Aggiunge alla risposta fino a tre brevi passaggi e mostra sotto ogni chat, per esempio «Dalla chat «Lettera al padrone di casa», 3 nov 2026». Faccia clic per aprire quella chat.

- Vengono cercate solo le sue chat di questa area di lavoro: non altre aree, non le chat di altre persone in un’area condivisa, non le chat nel cestino e non la chat in cui si trova.
- In questo modo non viene salvato nulla nella memoria. I passaggi di chat vecchie possono essere superati; controlli ciò che conta.
- Una chat o un messaggio che elimina non viene più cercato.
- Se chiede di una chat precedente mentre è disattivato, StarkLLM propone una volta di attivarlo.
- Quando lo disattiva, StarkLLM si ferma subito e chiede se eliminare l’indice di ricerca delle sue chat precedenti. Le sue chat restano.

## Cose da conservare e informazioni per tutti gli spazi di lavoro {#keep-and-global}

Quando esce da una chat o fa una pausa, una piccola scheda nell’angolo può indicare che StarkLLM ha notato qualcosa che potrebbe conservare. Proviene solo dai Suoi messaggi, mai da risposte, documenti o pagine web, e non viene salvato nulla finché Lei non fa clic. Per ogni cosa può scegliere **Conserva**, **Questo no** o **Non suggerire mai questo tipo** (i suggerimenti simili si fermano; può permetterli di nuovo in fondo alla memoria). La scheda compare al massimo una volta per chat, mai con **Usa la memoria** disattivato e non compare se non c’è nulla da conservare. Se la chiude, i suggerimenti restano in **Suggerimenti**.

Se qualcosa assomiglia a un ricordo già presente, per esempio un nuovo indirizzo, la scheda chiede «Sostituire “…” con “…”?». Scelga **Sostituisci**, **Conserva entrambi** o **No**. Un ricordo sostituito non viene eliminato: passa in **Precedenti** con le sue date, non viene usato nelle risposte e può riportarlo indietro con **Ripristina** o eliminarlo.

Con il globo su un ricordo lo usa in **tutti i miei spazi di lavoro**, per esempio il Suo nome, la Sua lingua o il Suo indirizzo. Può conservarne fino a 8. Contano negli stessi limiti degli altri ricordi, seguono l’interruttore **Usa la memoria** di ogni spazio di lavoro e le altre persone della Sua famiglia non li vedono mai.

Quando un ricordo non viene usato in una risposta da sei mesi, mostra **È ancora vero?** con **Sì, è ancora vero**, **Modifica** ed **Elimina**. Nulla viene mai eliminato da solo.

> **Nota:** La memoria è salvata su questo computer. Quando la protezione è attiva, il testo dei Suoi ricordi viene salvato cifrato. Veda [Account e protezione](help:account-protection#protection).
