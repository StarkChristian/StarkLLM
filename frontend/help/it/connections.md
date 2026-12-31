---
title: Connessioni, strumenti locali e altre app
summary: Colleghi StarkLLM alle app di questo computer, aggiunga i Suoi server di strumenti (MCP) e permetta ad altri programmi di usare StarkLLM con una chiave.
keywords: connessioni, app, MCP, server di strumenti, strumenti, strumenti locali, mcpb, pacchetto, installare, Obsidian, Zotero, Blender, altre app, API, VS Code, Cursor, chiave, integrazione, n8n
---

StarkLLM può collaborare con altri programmi su questo computer. A questo servono tre pagine in **Impostazioni** > **App e strumenti**: **Connessioni**, **Strumenti locali** e **Altre app**. Le connessioni e i server di strumenti richiedono l'app desktop e vengono fermati mentre l'interruttore della privacy è su Offline o Riservato.

## Collegare un'app {#connections}

**Connessioni** elenca connessioni pronte per le app più diffuse. StarkLLM installa da solo ciò che serve. Ogni voce mostra i sistemi su cui funziona, e l'elenco comprende, per esempio, Paperless-ngx, Nextcloud, Time, MarkItDown e Docling. Una connessione che legge file riceve solo i file delle cartelle che ha scelto Lei. Un Nextcloud su Internet è consentito solo con https.

1. Apra **Impostazioni** > **App e strumenti** > **Connessioni**.
2. Trovi l'app e clicchi su **Installa**. Legga **Prima di iniziare**: alcune app richiedono prima un passaggio dalla loro parte.
3. Compili il modulo, per esempio scelga una cartella con **Scegli cartella…**, poi clicchi su **Installa e collega**.
4. Dopo l'installazione, tutti gli strumenti della connessione sono disattivati. Attivi solo quelli che desidera.

Quando l'IA vuole usare uno strumento nella chat, prima Le chiede il permesso. Gli strumenti che si limitano a leggere possono essere consentiti per una sessione. Quelli che modificano, eseguono, inviano o eliminano chiedono ogni volta e mostrano tutto ciò che invierebbero. Password e chiavi sono conservate in Gestione credenziali di Windows.

Se una risposta in una chat ha usato i Suoi documenti, una pagina web o una ricerca web, StarkLLM chiede con più cautela in quella chat: uno strumento che modifica, esegue, invia o elimina qualcosa richiede inoltre che Lei spunti **Ho controllato gli argomenti e voglio che venga eseguito.**, e uno strumento che si limita a leggere chiede di nuovo, anche se lo ha consentito per la sessione. Dalla versione 2.9.1 questo vale anche per una risposta appena ricevuta, non solo per le chat che riapre più tardi.

Può anche installare una connessione in pacchetto (un file .mcpb) con **Scegli un file .mcpb…** oppure trascinandolo sulla pagina. StarkLLM mostra prima che cosa contiene; la installi solo se si fida della sua provenienza.

**Mostra il registro delle chiamate** elenca ogni chiamata agli strumenti. **Ferma tutte le connessioni** termina subito tutte le connessioni in esecuzione e dimentica gli strumenti consentiti per questa sessione.

## Strumenti locali {#local-tools}

**Impostazioni** > **App e strumenti** > **Strumenti locali** serve per i server di strumenti (MCP) che aggiunge Lei.

- **L'IA può chiedere strumenti** permette all'IA di richiedere gli strumenti di sola lettura di StarkLLM, per esempio elencare i file di un'area di lavoro o cercare nella base di conoscenza. Ogni chiamata richiede la Sua conferma.
- In **Server di strumenti (MCP) su questo computer**, clicchi su **Aggiungi un server di strumenti**. Gli dia un **Nome** e scelga **Un programma che StarkLLM avvia** oppure **Un server già in esecuzione su questo computer (indirizzo)**. Clicchi su **Aggiungi e avvia**.

Un server di strumenti è un programma a sé: funziona con i Suoi diritti e può usare Internet. Aggiunga solo server di cui si fida. Ogni server può essere fermato con **Ferma**, avviato con **Avvia** ed eliminato con **Rimuovi**. Se gli strumenti di un server cambiano, vengono disattivati finché non clicca su **Ho controllato le modifiche**.

## Permettere ad altre app di usare StarkLLM {#other-apps}

**Impostazioni** > **App e strumenti** > **Altre app** permette ai programmi di questo computer, come VS Code, Cursor, assistenti IA che supportano MCP o i Suoi script, di cercare nei Suoi documenti e di fare domande su di essi. Non possono modificare né eliminare nulla.

1. Attivi **Consenti altre app**. Solo l'amministratore può modificare questa impostazione.
2. In **Chiavi**, scriva un nome come "VS Code" e clicchi su **Crea chiave**. Copi subito la chiave: StarkLLM non può mostrarla di nuovo.
3. In **Configura un programma**, copi l'impostazione già pronta per il Suo programma.

> **Nota:** Ciò che un programma legge esce da StarkLLM. Un assistente cloud invia i passaggi che legge alla propria azienda. Colleghi solo programmi di cui si fida.

Per escludere un programma, elimini la sua chiave (**Elimina chiave**) oppure disattivi **Consenti altre app**.

## Il Suo n8n {#n8n}

**Impostazioni** > **App e strumenti** > **Strumenti locali** > **Il Suo n8n** collega StarkLLM al Suo n8n tramite l'accesso MCP di n8n. L'assistente lavora poi per Lei in n8n, senza fare clic nella pagina di n8n.

1. In n8n apra **Settings › AI › Instance level MCP** e faccia clic su **Enable**. In **Connect a client** scelga il token di accesso (API key), non OAuth, e lo copi. n8n lo mostra una sola volta.
2. In ogni workflow che l'assistente può vedere, attivi **Available in MCP** nelle impostazioni del workflow. I nuovi workflow creati dall'assistente lo hanno. Se l'assistente non trova workflow, nessuno è ancora disponibile in MCP; non c'è nulla di guasto.
3. In StarkLLM inserisca l'indirizzo di n8n (di solito http://127.0.0.1:5678) e il token, poi faccia clic su **Connetti**. Può anche incollare nel campo dell'indirizzo tutto il JSON che n8n mostra in **Connect a client**; StarkLLM ne ricava indirizzo e token.

Nella chat può ora chiedere all'assistente di elencare, spiegare, creare, modificare, eseguire e provare i workflow. Elencare, spiegare, creare e modificare avvengono senza domande. Eseguire un workflow, eseguirlo in prova, attivarlo ed eliminarlo attendono sempre il Suo **Conferma ed esegui** nella chat. La scheda mostra il nome del workflow e dice che cosa succederà: un'esecuzione usa i Suoi servizi reali e può inviare, pubblicare, pagare o modificare dati; un'esecuzione di prova usa dati di prova per i trigger, gli accessi e le richieste web, e gli altri passaggi vengono eseguiti davvero.

- **Backup:** prima di ogni modifica, eliminazione o ripristino, StarkLLM salva il workflow come file nella sua cartella dati (le ultime 20 versioni di ogni workflow). Sotto il risultato nella chat, **Ripristina la versione di prima di questa modifica** lo rimette com'era. La pagina elenca i backup di ogni workflow con la loro ora; **Ripristina** ne rimette uno dopo la Sua conferma. Un workflow eliminato torna come nuovo workflow, disattivato; quello vecchio resta nell'archivio di n8n.
- **Verificato:** dopo ogni modifica, StarkLLM rilegge il workflow da n8n e riporta solo ciò che ha riletto.
- **Connessione:** all'apertura di questa pagina StarkLLM controlla che n8n risponda; **Riconnetti** controlla di nuovo. Se n8n non era in esecuzione, la connessione torna da sola entro pochi minuti. Se n8n rifiuta il token salvato (succede quando n8n si riavvia), StarkLLM lo rimuove: crei un nuovo token in n8n e lo incolli qui.
- **Dove:** solo un indirizzo su questo computer o nella Sua rete domestica, oppure un host che aggiunge in **Altri host** (solo https). Il token è conservato in Gestione credenziali di Windows.

> **Nota:** n8n è un programma a sé dei suoi produttori. StarkLLM non lo include e non lo installa; Lei usa il Suo n8n. Usi una versione aggiornata di n8n (2.50.19 o successiva, 3.7.5 o successiva, oppure 3.8.1 o successiva) e la mantenga aggiornata: i suoi produttori pubblicano regolarmente delle correzioni.
