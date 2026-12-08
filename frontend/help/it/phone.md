---
title: Usare StarkLLM dal telefono
summary: Associ l'app StarkLLM per Android a questo PC per fare domande sui Suoi documenti e inviare foto di lettere, a casa o fuori casa.
keywords: telefono, cellulare, smartphone, android, app, associare, codice QR, rete di casa, wifi, fuori casa, relay, foto, fotocamera, app companion
---

Con l'app StarkLLM per Android può fare domande sui Suoi documenti e inviare foto di lettere dal telefono. I Suoi documenti e il modello di IA restano su questo PC: il telefono vi si collega, in forma cifrata, e solo dopo che lo ha associato. Il collegamento con il telefono si configura nell'app desktop, in **Impostazioni** > **App e connessioni** > **Telefono**.

## Associare il telefono {#phone}

1. Installi l'app StarkLLM sul Suo telefono Android. Per ora l'app è in un test chiuso su Google Play; la pagina **Telefono** spiega come partecipare.
2. Colleghi il telefono alla stessa rete Wi-Fi di questo PC.
3. Sul PC, apra **Impostazioni** > **App e connessioni** > **Telefono**. Accanto a **Consentire un telefono sulla rete di casa**, clicchi su **Attiva**. Se Windows chiede se StarkLLM può essere raggiunto in rete, lo consenta solo per le reti private (la Sua casa).
4. In **Associa un telefono**, clicchi su **Mostra codice QR** e lo scansioni con l'app StarkLLM. Il codice funziona una sola volta e solo per poco tempo; se è scaduto, ne mostri uno nuovo.

Mostri il codice QR solo al Suo telefono: chiunque lo scansioni può usare StarkLLM dalla Sua rete di casa. Si possono associare fino a dieci telefoni.

### Che cosa può fare un telefono

Ogni telefono associato è elencato in **Telefoni associati**. In **Questo telefono può:** scelga:

- **Solo fare domande**: legge aree di lavoro, chat, posta in arrivo e scadenze, e fa domande. Non modifica nulla.
- **Fare domande e inviare documenti**: invia anche foto e documenti, elimina chat e segna le scadenze come completate.
- **Fare domande, inviare e gestire questo PC**: avvia anche un backup e può mettere StarkLLM completamente offline. Il telefono chiede prima la Sua impronta digitale.

**Rimuovi** scollega subito un telefono. Non potrà più raggiungere StarkLLM finché non lo associa di nuovo.

### Fuori casa

Quando il collegamento con il telefono è attivo, può attivare anche **Telefoni fuori casa**. Poi spunti **Anche fuori casa (direttamente o tramite il relay)** per ogni telefono che può usarlo. Il telefono raggiunge così questo PC da altre reti: direttamente dove le reti lo consentono, altrimenti tramite il relay di StarkLLM. La connessione resta cifrata dal telefono fino a questo PC; il relay inoltra solo dati cifrati e non vede mai una domanda, una risposta o un documento.

Compaiono altre due opzioni: **Prova prima una connessione diretta (più veloce; il relay resta la riserva)** e **Apri una porta sul router per le connessioni dirette (UPnP / NAT-PMP)**, che resta disattivata finché non la attiva Lei.

### Quando il telefono non riesce a collegarsi

- Il telefono raggiunge StarkLLM solo mentre questo PC è acceso e StarkLLM è in esecuzione.
- Nelle modalità di privacy Offline e Riservato il collegamento con il telefono è chiuso. Torni a **Connesso** per usarlo di nuovo. Veda [Interruttore della privacy](help:privacy).
- Clicchi su **Disattiva** accanto a **Consentire un telefono sulla rete di casa** per chiudere il collegamento per tutti i telefoni.
