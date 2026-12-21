---
title: Memoria a lungo termine
summary: Lasci che StarkLLM ricordi i fatti che sceglie Lei, come preferenze o nomi, e li veda, modifichi, fissi o elimini.
keywords: memoria, memoria a lungo termine, ricordare, ricorda questo, fatti, preferenze, suggerimenti, fissare, dimenticare, eliminare memoria, esportare memoria
---

La memoria a lungo termine contiene brevi fatti che StarkLLM deve tenere presenti nelle chat successive, per esempio "Il mio padrone di casa è il signor Weber" o "Rispondi con frasi brevi". La memoria appartiene a un'area di lavoro: ogni area di lavoro ha la propria.

## Come funziona la memoria {#memory}

StarkLLM conserva solo ciò che sceglie Lei. Il testo di documenti, pagine web, e-mail o strumenti non diventa mai memoria da solo. Ci sono tre modi per aggiungere un ricordo:

- **Da un messaggio.** Sotto un messaggio nella chat, prema **Ricorda questo**. Controlli o accorci il testo, poi prema **Salva nella memoria**. Se il testo viene da una risposta, tenga solo ciò che sa essere vero, perché le risposte possono riprendere documenti o pagine web.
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

## Attivare o disattivare la memoria {#memory-switches}

Ogni area di lavoro ha due interruttori. Li trova in alto nella memoria e in **Impostazioni > Istruzioni per questa area di lavoro**. Valgono solo per lei, anche in un’area di lavoro condivisa.

- **Usa la memoria** (attivo finché non lo disattiva): le voci salvate accompagnano le sue domande. Se è disattivato, nessuna viene usata dalla domanda successiva. L’elenco resta e può riattivarlo.
- **Consulta le chat precedenti** (disattivato finché non lo attiva): vedi sotto.

## Consultare le chat precedenti {#earlier-chats}

Se è attivo, StarkLLM cerca la sua domanda nelle sue chat precedenti della stessa area di lavoro, per esempio «Cosa abbiamo detto l’ultima volta sul padrone di casa?». Aggiunge alla risposta fino a tre brevi passaggi e mostra sotto ogni chat, per esempio «Dalla chat «Lettera al padrone di casa», 3 nov 2026». Faccia clic per aprire quella chat.

- Vengono cercate solo le sue chat di questa area di lavoro: non altre aree, non le chat di altre persone in un’area condivisa, non le chat nel cestino e non la chat in cui si trova.
- In questo modo non viene salvato nulla nella memoria. I passaggi di chat vecchie possono essere superati; controlli ciò che conta.
- Una chat o un messaggio che elimina non viene più cercato.
- Se chiede di una chat precedente mentre è disattivato, StarkLLM propone una volta di attivarlo.
- Quando lo disattiva, StarkLLM si ferma subito e chiede se eliminare l’indice di ricerca delle sue chat precedenti. Le sue chat restano.

> **Nota:** La memoria è salvata su questo PC. Quando la protezione è attiva, il testo dei Suoi ricordi viene salvato cifrato. Veda [Account e protezione](help:account-protection#protection).
