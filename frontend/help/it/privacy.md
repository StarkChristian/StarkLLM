---
title: Interruttore della privacy e rete
summary: Scelga Connesso, Offline o Riservato, veda che cosa blocca ogni modalità e controlli ogni connessione stabilita da StarkLLM.
keywords: privacy, offline, completamente offline, riservato, connesso, internet, rete, connessioni, telemetria, cookie, regole dei siti, strumenti locali, registro di rete, esportare
---

StarkLLM non si collega a Internet a meno che Lei non attivi una funzione che lo richiede. L'interruttore della privacy nella barra superiore Le permette di interrompere tutte le connessioni in un colpo solo, e **Impostazioni** > **Privacy e sicurezza** > **Privacy e rete** mostra ogni connessione stabilita dall'app.

## Le tre modalità di privacy {#levels}

L'interruttore si trova alla fine della barra superiore, in ogni pagina. Ha tre posizioni:

- **Connesso**: sono consentite le funzioni Internet che ha attivato, per esempio la ricerca web, le attività web, gli aggiornamenti, il download dei modelli, i fornitori di IA online e il collegamento con il telefono.
- **Offline**: non va nulla su Internet. Ricerca web, attività web, aggiornamenti, download, fornitori di IA online, server di strumenti e collegamento con il telefono sono disattivati. Tutto ciò che è su questo PC continua a funzionare: chat, documenti, ricerca e modello di IA.
- **Riservato**: come Offline, e inoltre StarkLLM non esegue attività in una cartella di progetto e i suoi pulsanti di copia non mettono nulla negli appunti. I Suoi documenti non lasciano mai questo PC.

Tenga il puntatore su una posizione per leggere che cosa consente. Una modalità più riservata viene impostata subito. Una modalità meno riservata chiede prima conferma: scelga **Passa a «Connesso»** (o **Passa a «Offline»**) per confermare, oppure **Resta privato** per mantenere la modalità attuale. Offline e Riservato fermano anche ciò che è in corso in quel momento: i download e le risposte online si interrompono subito. Due eccezioni: una ricerca web già avviata può durare ancora qualche secondo e, con Docker, un download già iniziato del motore stesso prosegue fino alla fine.

La modalità viene mantenuta dopo un riavvio ed è applicata dall'app e dal suo motore, non solo dalla pagina. Mentre è in Offline o Riservato, l'interruttore **Ricerca web** e la modalità **Attività web** nella chat appaiono disattivati; ciò che aveva attivato torna quando ritorna a Connesso.

> **Nota:** Il primo avvio richiede Internet una volta, per scaricare il motore e un modello di IA. Lo faccia prima di passare a Offline.

Nell'app desktop, anche il menu nell'area di notifica mostra la modalità attuale.

## La pagina Privacy e rete {#settings}

Apra **Impostazioni** > **Privacy e sicurezza** > **Privacy e rete**. Lì trova:

- **Modalità di privacy**: lo stesso interruttore della barra superiore, con una breve spiegazione.
- **Che cosa blocca ogni modalità**: una tabella che mostra, funzione per funzione, che cosa è **Consentito** e che cosa è **Disattivato** in ogni modalità.
- Nell'app desktop, la sezione per **Lucy by StarkLLM**, la finestra del browser usata per le attività web: **Elimina i suoi cookie e accessi**, la Sua scelta per **Banner dei cookie nelle attività web** (**Accetta**, **Solo i necessari** o non ancora decisa), le regole dei siti che ha impostato ("sempre consentito" o "mai", ciascuna con **Rimuovi**), **Strumenti locali di questo PC** e **Attività web pianificate**. Veda [Attività web](help:web-tasks).
- **Connessioni**: l'elenco di tutte le connessioni in uscita dell'app e del suo motore, con ora, destinazione, scopo, dimensione ed esito.

Sopra l'elenco può mostrare **Tutte** le connessioni, solo quelle **Uscite da questo PC** oppure solo quelle **Bloccate**. Tolga la spunta da **Live** per fermare l'aggiornamento dell'elenco, usi **Aggiorna** per aggiornarlo a mano, lo esporti come **CSV** o **JSON**, oppure lo cancelli con **Svuota elenco**.

L'elenco mostra l'host e la dimensione, mai l'indirizzo di una pagina, un termine di ricerca o un nome di file. Viene conservato solo su questo PC. StarkLLM non invia dati di utilizzo (telemetria) in nessuna modalità.

I programmi che StarkLLM non controlla, come Ollama stesso, Docker o il Suo browser, non compaiono in questo elenco.
