---
title: Usare StarkLLM dal telefono
summary: Associ l'app StarkLLM per Android a questo computer per fare domande sui Suoi documenti e inviare foto di lettere, a casa o fuori casa.
keywords: telefono, cellulare, smartphone, android, app, associare, codice QR, rete di casa, wifi, fuori casa, relay, foto, fotocamera, app companion
---

Con l'app StarkLLM per Android può fare domande sui Suoi documenti e inviare foto di lettere dal telefono. I Suoi documenti e il modello di IA restano su questo computer: il telefono vi si collega, in forma cifrata, e solo dopo che lo ha associato. Il collegamento con il telefono si configura nell'app desktop, in **Impostazioni** > **Telefono**.

## Associare il telefono {#phone}

1. Installi l'app StarkLLM sul Suo telefono Android. Per ora l'app è in un test chiuso su Google Play; la pagina **Telefono** spiega come partecipare.
2. Colleghi il telefono alla stessa rete Wi-Fi di questo computer.
3. Sul computer, apra **Impostazioni** > **Telefono**. Accanto a **Consentire un telefono sulla rete di casa**, clicchi su **Attiva**. Se Windows chiede se StarkLLM può essere raggiunto in rete, lo consenta solo per le reti private (la Sua casa).
4. In **Associa un telefono**, clicchi su **Mostra codice QR** e lo scansioni con l'app StarkLLM. Il codice funziona una sola volta e solo per poco tempo; se è scaduto, ne mostri uno nuovo.
5. Il telefono e il computer mostrano ora le stesse sei cifre. Se corrispondono, prema **Consenti** sul computer. Un telefono viene associato solo dopo che Lei lo ha consentito, e **Non permettere** lo rifiuta. Se non fa nulla per due minuti, l'associazione si interrompe.

Mostri il codice QR solo al Suo telefono: chiunque lo scansioni può usare StarkLLM dalla Sua rete di casa. Si possono associare fino a dieci telefoni.

### Se il telefono non legge il codice {#qr-tips}

- Tenga fermo il telefono, con tutto il codice nell'immagine, né troppo vicino né troppo lontano.
- Uno schermo molto luminoso può sbiadire il codice. Abbassi un po' la luminosità dello schermo del computer.
- Il codice sul computer è grande e ha un bordo bianco. Lasci libero il bordo: non lo copra e non renda la finestra così stretta che il codice diventi piccolo.
- Dopo circa dieci secondi senza risultato, anche l'app lo suggerisce. Può anche chiudere la fotocamera e toccare **Incolla il link**. Sul computer, **Copia link** sotto il codice dà lo stesso link del codice. Funziona una sola volta, come il codice, quindi lo usi solo per il Suo telefono.
- Se il computer non ha accettato il telefono, l'app lo dice. Tocchi **Scansiona di nuovo** per riaprire la fotocamera. Se il codice è scaduto, ne mostri uno nuovo sul computer.
- La fotocamera si apre solo quando tocca il pulsante per scansionare, non da sola.

### Che cosa può fare un telefono

Ogni telefono associato è elencato in **Telefoni associati**. In **Questo telefono può:** scelga:

- **Solo fare domande**: legge aree di lavoro, chat, posta in arrivo e scadenze, e fa domande. Non modifica nulla.
- **Fare domande e inviare documenti**: invia anche foto e documenti, elimina chat e segna le scadenze come completate.
- **Fare domande, inviare e gestire questo computer**: avvia anche un backup e può mettere StarkLLM completamente offline. Il telefono chiede prima la Sua impronta digitale.

**Rimuovi** scollega subito un telefono. Non potrà più raggiungere StarkLLM finché non lo associa di nuovo.

### Inviare una foto o un documento

Il telefono invia un documento o una foto a questo computer, e il computer lo legge. L'app Le dice come è andata:

- Quando il computer lo ha letto: «Il computer lo ha letto. Ora può fare domande al riguardo.»
- Quando il computer non riesce a leggerlo: «Il computer non può leggere questo file.» Il messaggio resta sullo schermo finché non lo chiude, perché nessuna domanda troverà quel documento.
- Un file più grande di 100 MB non viene inviato. L'app lo dice subito: «Questo file supera i 100 MB; il computer non lo accetta.»
- In una chat, un documento che allega compare come una piccola etichetta con il suo nome sopra la casella del messaggio, finché non arriva la risposta alla Sua domanda successiva. Il documento va insieme a quella domanda, così il computer lo guarda per primo.

Le foto vengono lette sul computer, nelle lingue impostate in [Lettura di foto e scansioni](help:letters-in#ocr). Quando le cifre di una risposta possono provenire da una foto o da una scansione, l'app mostra una riga sotto la prima risposta al riguardo e nella pagina delle sue fonti: «Letto da un'immagine: controlli gli importi, le date e i numeri sull'originale.»

### Scadenze e promemoria sul telefono

Il telefono mostra le scadenze trovate dal computer. Conserva anche le scadenze dei prossimi 30 giorni, così i promemoria arrivano anche quando il computer è spento. **Fatto** sul telefono segna la scadenza come completata anche sul computer, per un telefono che può inviare documenti. Nell'app, in **Promemoria delle scadenze**, può attivare i promemoria. Quando il telefono è a casa, interroga il computer a intervalli di qualche ora. Quando il computer è spento, i promemoria arrivano comunque, dall'elenco che il telefono ha letto per ultimo. Non si usa alcun account cloud.

### Fuori casa

Quando il collegamento con il telefono è attivo, può attivare anche **Telefoni fuori casa**. Poi spunti **Anche fuori casa (direttamente o tramite il relay)** per ogni telefono che può usarlo. Il telefono raggiunge così questo computer da altre reti: direttamente dove le reti lo consentono, altrimenti tramite il relay di StarkLLM. La connessione resta cifrata dal telefono fino a questo computer; il relay inoltra solo dati cifrati e non vede mai una domanda, una risposta o un documento.

Compaiono altre due opzioni: **Prova prima una connessione diretta (più veloce; il relay resta la riserva)** e **Apri una porta sul router per le connessioni dirette (UPnP / NAT-PMP)**, che resta disattivata finché non la attiva Lei.

### Quando il telefono non riesce a collegarsi

- Il telefono raggiunge StarkLLM solo mentre questo computer è acceso e StarkLLM è in esecuzione.
- Nelle modalità di privacy Offline e Riservato il collegamento con il telefono è chiuso. Torni a **Connesso** per usarlo di nuovo. Veda [Interruttore della privacy](help:privacy).
- Clicchi su **Disattiva** accanto a **Consentire un telefono sulla rete di casa** per chiudere il collegamento per tutti i telefoni.
- Un'app aperta si accorge entro circa 15 secondi quando il computer non c'è più, quando è tornato o quando ha rimosso il telefono. Se il computer ha rimosso il telefono, l'app dice che non è più associato, e Lei lo associa di nuovo.
