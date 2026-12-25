---
title: Istruzioni e modelli di prompt
summary: Dica a StarkLLM chi è e come deve rispondere, assegni a un'area di lavoro un ruolo proprio e riutilizzi i prompt con i modelli.
keywords: istruzioni personalizzate, profilo, persona, prompt di sistema, istruzioni dell'area di lavoro, ruolo, tono, stile, modello di prompt, modelli, variabili, riutilizzare prompt
---

Le istruzioni cambiano il modo in cui StarkLLM risponde, senza che debba ripeterle in ogni messaggio. Le istruzioni personalizzate valgono ovunque; le istruzioni dell'area di lavoro valgono solo in un'area di lavoro.

## Istruzioni personalizzate {#instructions}

Apra **Impostazioni** > **Risposte e modello di IA** > **Su di Lei e come rispondere**. Ci sono due campi:

- **Su di Lei**: ciò che StarkLLM deve sapere di Lei, per esempio il Suo lavoro o la città in cui vive.
- **Come deve rispondere StarkLLM**: per esempio "Sii sempre conciso", "Usa elenchi puntati" o "Usa un tono formale".

Scelga **Salva istruzioni**. Vengono usate per le risposte del Suo account in tutte le aree di lavoro.

## Istruzioni per un'area di lavoro {#workspace}

Un'area di lavoro può avere un ruolo proprio, per esempio assistente di programmazione, analista legale o insegnante di lingue.

1. Passi all'area di lavoro che vuole modificare. La pagina agisce sempre sull'area di lavoro attiva e ne mostra il nome.
2. Apra **Impostazioni** > **Risposte e modello di IA** > **Istruzioni per questa area di lavoro**.
3. Scriva le istruzioni in **Prompt di sistema dell'area di lavoro**.
4. Scelga **Salva istruzioni**.

Le istruzioni valgono per tutti i nuovi messaggi in quest'area di lavoro. Anche le Sue istruzioni personalizzate restano valide. Per tornare al comportamento normale di StarkLLM, svuoti il campo e scelga di nuovo **Salva istruzioni**.

Se nessuna area di lavoro è attiva, la pagina Le chiede di passare prima a una di esse.

## Le mie parole {#glossary}

Le Sue traduzioni di parole delle Sue lettere, per esempio «Nebenkosten» = «spese accessorie». StarkLLM le usa quando una tale parola è nella Sua domanda o nel documento, anche quando traduce.

**Impostazioni** > **Risposte e modello di IA** > **Le mie parole**: **Parola nella lettera**, **La Sua traduzione**, **Aggiungi**. **Carica da file** / **Salva come file**.

Può anche dirlo nella chat: «Traduci sempre Nebenkosten come spese accessorie». StarkLLM chiede prima di salvare.

Salvato solo su questo PC e cifrato quando la protezione è attiva (Impostazioni, Protezione).

## Modelli di prompt {#templates}

Un modello di prompt è un testo che usa spesso, salvato in modo da poterlo inserire con due clic.

1. Nella chat, scelga il pulsante **+** accanto alla casella dei messaggi, poi **Aggiungi un modello di prompt**.
2. In **Modelli di prompt**, scelga **Crea**.
3. Inserisca un **Titolo**, il **Contenuto del prompt** e, se vuole, **Tag (facoltativi)** separati da virgole.
4. Scelga **Salva modello**.

Per usare un modello, ci clicchi sopra nell'elenco. Il suo testo viene aggiunto alla casella dei messaggi, dopo ciò che ha già scritto. Può ancora modificarlo prima di inviarlo.

I modelli possono contenere spazi da compilare tra doppie parentesi graffe, per esempio `{{customer}}` o `{{date}}`. Quando sceglie un modello di questo tipo, StarkLLM Le chiede di compilare ogni spazio (**Compili le variabili del modello**); scelga **Inserisci prompt** per aggiungere il testo completo.

Usi **Cerca modelli...** per trovare un modello in base al titolo o ai tag. **Modifica** cambia un modello; **Elimina** lo rimuove dopo la Sua conferma.
