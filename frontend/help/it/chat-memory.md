---
title: Chat lunghe e memoria della conversazione
summary: Veda quanta memoria dell’IA occupa una chat, riassuma una chat lunga e scelga quando StarkLLM lo fa da sé.
keywords: token, contesto, dimensione del contesto, memoria della conversazione, chat lunga, riepilogo, riassumere, comprimere, dimenticare, indicatore, impostazioni della chat
---

Un modello di IA può leggere solo una quantità limitata di testo alla volta: la sua dimensione del contesto, contata in token (circa tre quarti di parola ciascuno). La Sua domanda, le istruzioni, i passaggi dei Suoi documenti e la chat finora devono starci dentro.

## L’indicatore della memoria {#meter}

Sotto il modello di IA nella barra laterale, una piccola barra mostra quanta parte della dimensione del contesto del modello attuale la chat ha occupato all’ultima risposta, per esempio «6.2k / 16k · 38 %». Ci passi sopra per vedere cosa la riempie: cronologia della chat, documenti, riepilogo della chat e istruzioni. Faccia clic per aprire il riepilogo della chat.

## Il riepilogo di una chat lunga {#summary}

Quando la memoria si riempie, StarkLLM scrive per l’IA un breve riepilogo della parte più vecchia della chat: ciò che Lei le ha chiesto di rispettare, i dati che ha fornito, obiettivi, decisioni, documenti e domande aperte. I Suoi messaggi restano nella chat; cambia solo ciò che legge l’IA. Una riga nella chat mostra dove finisce il riepilogo.

- Sotto una risposta, scelga **Riassumi tutto fino a qui** per farlo di persona.
- Nella finestra del riepilogo può leggerlo e correggerlo, annullarlo o **iniziare una nuova chat con questo riepilogo**.

## Fissare ciò che deve restare {#pins}

Alcune cose devono arrivare all’IA parola per parola, come una clausola di un contratto o un indirizzo esatto. Scelga la puntina sotto un messaggio: resta così intero in ciò che l’IA legge, anche in una chat molto lunga. Nella finestra del riepilogo vede i messaggi fissati, può toglierli e fissare un documento dello spazio di lavoro: l’IA lo sa a ogni domanda e i suoi passaggi hanno la precedenza quando StarkLLM cerca. In una chat si possono fissare fino a 10 messaggi e 5 documenti.

## Impostazioni delle chat {#settings}

In **Impostazioni › Risposte e modello di IA** scegli:

- se le chat lunghe vengono riassunte automaticamente;
- a quale livello di riempimento della memoria (75 % di norma);
- quanti dei turni più recenti (una domanda con la sua risposta) restano sempre parola per parola (3 di norma);
- la dimensione del contesto del modello attuale. StarkLLM non supera mai ciò che questo PC consente. Più grande significa che l’IA legge di più in una volta, ma serve più memoria e risponde più lentamente.
