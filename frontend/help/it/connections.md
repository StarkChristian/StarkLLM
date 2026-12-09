---
title: Connessioni, strumenti locali e altre app
summary: Colleghi StarkLLM alle app di questo PC, aggiunga i Suoi server di strumenti (MCP) e permetta ad altri programmi di usare StarkLLM con una chiave.
keywords: connessioni, app, MCP, server di strumenti, strumenti, strumenti locali, mcpb, pacchetto, installare, Obsidian, Zotero, Blender, altre app, API, VS Code, Cursor, chiave, integrazione
---

StarkLLM può collaborare con altri programmi su questo PC. A questo servono tre pagine in **Impostazioni** > **App e connessioni**: **Connessioni**, **Strumenti locali** e **Altre app**. Le connessioni e i server di strumenti richiedono l'app desktop e vengono fermati mentre l'interruttore della privacy è su Offline o Riservato.

## Collegare un'app {#connections}

**Connessioni** elenca connessioni pronte per le app più diffuse. StarkLLM installa da solo ciò che serve.

1. Apra **Impostazioni** > **App e connessioni** > **Connessioni**.
2. Trovi l'app e clicchi su **Installa**. Legga **Prima di iniziare**: alcune app richiedono prima un passaggio dalla loro parte.
3. Compili il modulo, per esempio scelga una cartella con **Scegli cartella…**, poi clicchi su **Installa e collega**.
4. Dopo l'installazione, tutti gli strumenti della connessione sono disattivati. Attivi solo quelli che desidera.

Quando l'IA vuole usare uno strumento nella chat, prima Le chiede il permesso. Gli strumenti che si limitano a leggere possono essere consentiti per una sessione. Quelli che modificano, eseguono, inviano o eliminano chiedono ogni volta e mostrano tutto ciò che invierebbero. Password e chiavi sono conservate in Gestione credenziali di Windows.

Può anche installare una connessione in pacchetto (un file .mcpb) con **Scegli un file .mcpb…** oppure trascinandolo sulla pagina. StarkLLM mostra prima che cosa contiene; la installi solo se si fida della sua provenienza.

**Mostra il registro delle chiamate** elenca ogni chiamata agli strumenti. **Ferma tutte le connessioni** termina subito tutte le connessioni in esecuzione e dimentica gli strumenti consentiti per questa sessione.

## Strumenti locali {#local-tools}

**Impostazioni** > **App e connessioni** > **Strumenti locali** serve per i server di strumenti (MCP) che aggiunge Lei.

- **Attiva l'host MCP locale** permette all'IA di richiedere gli strumenti di sola lettura di StarkLLM, per esempio elencare i file di un'area di lavoro o cercare nella base di conoscenza. Ogni chiamata richiede la Sua conferma.
- In **Server di strumenti (MCP) su questo PC**, clicchi su **Aggiungi un server di strumenti**. Gli dia un **Nome** e scelga **Un programma che StarkLLM avvia** oppure **Un server già in esecuzione su questo PC (indirizzo)**. Clicchi su **Aggiungi e avvia**.

Un server di strumenti è un programma a sé: funziona con i Suoi diritti e può usare Internet. Aggiunga solo server di cui si fida. Ogni server può essere fermato con **Ferma**, avviato con **Avvia** ed eliminato con **Rimuovi**. Se gli strumenti di un server cambiano, vengono disattivati finché non clicca su **Ho controllato le modifiche**.

## Permettere ad altre app di usare StarkLLM {#other-apps}

**Impostazioni** > **App e connessioni** > **Altre app** permette ai programmi di questo PC, come VS Code, Cursor, assistenti IA che supportano MCP o i Suoi script, di cercare nei Suoi documenti e di fare domande su di essi. Non possono modificare né eliminare nulla.

1. Attivi **Consenti altre app**. Solo l'amministratore può modificare questa impostazione.
2. In **Chiavi**, scriva un nome come "VS Code" e clicchi su **Crea chiave**. Copi subito la chiave: StarkLLM non può mostrarla di nuovo.
3. In **Configura un programma**, copi l'impostazione già pronta per il Suo programma.

> **Nota:** Ciò che un programma legge esce da StarkLLM. Un assistente cloud invia i passaggi che legge alla propria azienda. Colleghi solo programmi di cui si fida.

Per escludere un programma, elimini la sua chiave (**Elimina chiave**) oppure disattivi **Consenti altre app**.
