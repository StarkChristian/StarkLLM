---
title: Chat lunghe e memoria della conversazione
summary: Veda quanta memoria dell'IA occupa una chat, riassuma una chat lunga e scelga quando StarkLLM lo fa da sé.
keywords: token, contesto, dimensione del contesto, memoria della conversazione, chat lunga, riepilogo, riassumere, comprimere, dimenticare, indicatore, impostazioni della chat
---

Un modello di IA può leggere solo una quantità limitata di testo alla volta: la sua dimensione del contesto, contata in token (circa tre quarti di parola ciascuno). La Sua domanda, le istruzioni, i passaggi dei Suoi documenti e la chat finora devono starci dentro.

## L'indicatore della memoria {#meter}

Sotto il modello di IA nella barra laterale, una piccola barra mostra quanta parte della dimensione del contesto del modello attuale la chat ha occupato all'ultima risposta, per esempio «6.2k / 16k · 38 %». Ci passi sopra con il puntatore per vedere che cosa la riempie: cronologia della chat, documenti, riepilogo della chat e istruzioni. Faccia clic per aprire il riepilogo della chat.

## Il riepilogo di una chat lunga {#summary}

Quando la memoria si riempie, StarkLLM scrive per l'IA un breve riepilogo della parte più vecchia della chat: ciò che Lei le ha chiesto di rispettare, i dati che ha fornito, obiettivi, decisioni, documenti e domande aperte. I Suoi messaggi restano nella chat; cambia solo ciò che legge l'IA. Una riga nella chat mostra dove finisce il riepilogo.

- Sotto una risposta, scelga **Riassumi tutto fino a qui** per farlo Lei.
- Nella finestra del riepilogo può leggerlo e correggerlo, toglierlo con **Annulla il riepilogo** o scegliere **Inizia una nuova chat con questo riepilogo**.

StarkLLM confronta le cifre e le date del riepilogo con i Suoi messaggi. «(?)» dopo una cifra significa che lì non è stata trovata: La preghiamo di controllarla. Se un messaggio della chat sembrava una truffa, il riepilogo lo conserva sotto **Avvisi**. In un riepilogo può comunque mancare qualcosa: fissi quindi ciò che è importante.

Sta lavorando a un discorso o a una lettera in una chat lunga? Scriva: «Mostrami il discorso intero così com'è». StarkLLM mostra allora la versione più recente parola per parola, così come si trova nella chat; l'IA non la riscrive. Le modifiche che Lei ha chiesto e che mancano ancora sono indicate sotto. Funziona se la chat contiene almeno due versioni del testo, l'area di lavoro non ha documenti e Lei non chiede altro. Altrimenti risponde l'IA e il testo può cambiare: lo confronti con la versione precedente.

## Fissare ciò che deve restare {#pins}

Alcune cose devono arrivare all'IA parola per parola, come una clausola di un contratto o un indirizzo esatto. Scelga la puntina sotto un messaggio: resta così intero in ciò che l'IA legge, anche in una chat molto lunga. Nella finestra del riepilogo vede i messaggi fissati, può toglierli e fissare un documento dello spazio di lavoro: l'IA lo sa a ogni domanda e i suoi passaggi hanno la precedenza quando StarkLLM cerca. In una chat si possono fissare fino a 10 messaggi e 5 documenti.

## Impostazioni delle chat {#settings}

Apra **Impostazioni** > **Risposte e modello di IA**. Lì decide con **Riassumi automaticamente le chat lunghe** se StarkLLM lo fa da sé. Le altre scelte sono nella parte **Per esperti**:

- **Quando una chat lunga viene riassunta**: quanto deve essere piena la memoria (75 % di norma).
- **Ultime domande conservate parola per parola**: questo numero di domande, con le risposte, non viene mai riassunto (3 di norma).
- **Quanto legge l'IA in una volta**: la dimensione del contesto del modello attuale. StarkLLM non supera mai ciò che questo computer consente. Più grande significa che l'IA legge di più in una volta, ma serve più memoria e risponde più lentamente.
