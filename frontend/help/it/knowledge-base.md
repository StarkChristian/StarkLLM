---
title: Base di conoscenza
summary: Lasci che StarkLLM legga intere cartelle di documenti su questo PC, le mantenga ricercabili e le usi nelle risposte.
keywords: base di conoscenza, cartella, cartelle, indice, indicizzazione, sincronizzazione, documenti, file, cercare nei miei file, aggiungere cartella, tipi di file, kb
---

La Base di conoscenza è un insieme di cartelle su questo PC che StarkLLM legge e mantiene ricercabili. Quando la attiva nella chat, le risposte possono usare ciò che è scritto in questi documenti.

## Aggiungere e gestire le cartelle {#kb}

Apra **Base di conoscenza** nella navigazione principale.

In alto, il riquadro **La Sua cartella della base di conoscenza** mostra la cartella che StarkLLM ha creato per Lei. Vi metta i documenti: StarkLLM legge da solo i file nuovi e modificati. **Copia percorso** copia la sua posizione e nell'app desktop **Apri cartella** la apre. La prima volta StarkLLM aggiunge da solo questa cartella all'elenco; se l'ha rimossa, **Aggiungi questa cartella** la aggiunge di nuovo.

> **Nota:** Se questa cartella è sincronizzata con un servizio cloud, StarkLLM La avvisa: i file che vi mette vengono caricati anche su quel servizio.

Per aggiungere una sua sottocartella come voce a sé:

1. Scelga **Aggiungi cartella**.
2. Selezioni la cartella nell'elenco (il doppio clic apre una cartella, **Vai su** torna indietro) oppure scelga **Inserisci percorso manualmente** e scriva il percorso. Nell'app desktop può usare **Scegli cartella…**.
3. Se vuole, scriva un **Nome cartella**, poi scelga **Aggiungi cartella**.

Qui si possono aggiungere solo cartelle che si trovano dentro la Sua cartella della base di conoscenza. Per le lettere in altre cartelle, usi [Lettere da una cartella](help:letters-in#folder).

Apra una cartella nell'elenco per vederne i documenti. All'apertura, il disco viene controllato in silenzio per eventuali modifiche. I pulsanti di una cartella:

- **Sincronizza ora**: cerca file aggiunti, modificati ed eliminati.
- **Indicizza tutto**: legge tutti i documenti ancora in attesa.
- **Elimina cartella**: rimuove la cartella dalla Base di conoscenza. I file sul Suo computer non vengono eliminati.

Ogni documento mostra il suo stato (**Indicizzato**, **In sospeso**, **Indicizzazione** o **Non riuscito**). **Anteprima** ne mostra il testo, **Indici** rilegge quel singolo documento. Usi **Filtra documenti…** per trovare un file e **Cerca cartelle…** in alto per trovare una cartella.

## Usarla nella chat {#use}

1. Nella chat, scelga **Base di conoscenza** sopra la casella dei messaggi. Diventa **Base di conoscenza attiva**.
2. Accanto, un secondo pulsante mostra in quali cartelle si cerca, per esempio **Ricerca in tutte le cartelle della base di conoscenza**. Lo scelga per selezionare le cartelle usate da quest'area di lavoro, poi **Salva impostazioni**.

I documenti che ha aggiunto a un'area di lavoro appartengono comunque a quell'area di lavoro; questa scelta riguarda solo le cartelle della Base di conoscenza.

## Impostazioni della Base di conoscenza {#settings}

Apra **Impostazioni** > **Documenti e lettere** > **Base di conoscenza**. La pagina elenca i **Tipi di file supportati**: PDF, TXT, MD, MARKDOWN, CSV, DOCX, XLSX, EPUB, PPTX, HTML, JSON, XML, LOG, PNG, JPG, JPEG, WEBP, TIF e TIFF. Gli altri formati non vengono indicizzati. La pagina ha anche l'interruttore **Indicizzazione automatica al caricamento**; dopo una modifica scelga **Salva impostazioni della base di conoscenza**.

Il modo in cui si cerca nei documenti si imposta in una pagina a parte: veda [Ricerca nei documenti](help:document-search#rag).
