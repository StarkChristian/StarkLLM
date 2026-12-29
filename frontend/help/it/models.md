---
title: Modelli di IA
summary: Scelga, scarichi e rimuova modelli di IA nell'Hub dei modelli, veda quali sono adatti a questo computer e regoli il modo in cui vengono generate le risposte.
keywords: modello, modelli, modello di IA, hub dei modelli, scaricare modello, installare, eliminare modello, cambiare modello, ollama, cloud, chiave API, temperatura, scheda grafica, GPU, memoria, consigliato
---

StarkLLM risponde con un modello di IA che funziona su questo computer. Al primo avvio, l'app desktop sceglie un modello adatto al Suo hardware e la dashboard spiega una volta questa scelta. Può cambiare modello in qualsiasi momento.

## L'Hub dei modelli {#hub}

Apra l'Hub dei modelli con il pulsante **Modello IA** in basso nella barra laterale (mostra il modello in uso), oppure prema `Ctrl+K` e scelga **Hub dei modelli e selettore**.

In alto, l'hub mostra **Questo computer** (memoria, scheda grafica, spazio libero su disco) e quale modello StarkLLM consiglia per esso, e perché. Può anche indicare un modello **Per domande sulle immagini**.

Su un computer con poca memoria, il modello consigliato dipende anche dalla Sua lingua, perché alcuni modelli piccoli scrivono certe lingue meglio di altre.

L'hub ha due schede:

- **Modelli consigliati**: modelli che può scaricare. Li filtri per categoria (per esempio **Programmazione**, **Immagini** o **Compatti**). Ogni scheda mostra la dimensione del download e se il modello è adatto a questo computer: **Adatto**, **Al limite (più lento)** o **Non adatto**, con il motivo in una riga. I migliori riportano **Consigliato per questo computer**.
- **Modelli locali installati**: i modelli già presenti su questo computer. Quello in uso è contrassegnato come **Attivo**.

Per scaricare un modello, scelga **Installa modello** sulla sua scheda. Una barra mostra l'avanzamento e, dopo qualche secondo, il tempo rimanente. Può anche scrivere il nome di qualsiasi modello Ollama nella casella in alto e scegliere **Scarica modello**.

Per cambiare modello, scelga **Seleziona come attivo** (prima scheda) o **Usa questo modello** (seconda scheda). Per liberare spazio su disco, scelga **Elimina** su un modello installato e confermi.

Nell'app desktop, i modelli installati mostrano anche quanto sono adatti alle attività web.

> **Nota:** Per scaricare serve l'interruttore della privacy su **Connesso**. I modelli già presenti su questo computer funzionano in tutte le modalità. Solo l'amministratore di questo StarkLLM può installare o eliminare modelli; gli altri account scelgono tra quelli installati.

## Impostazioni del modello {#settings}

Apra **Impostazioni** > **Risposte e modello di IA**.

Il modello si sceglie in **Modello di IA**; l'elenco mostra quanto ogni modello è adatto a questo computer.

Il resto si trova nella parte **Per esperti**, all'inizio chiusa. In **Dove funziona l'IA** scelga:

- **Su questo computer**: il modello funziona su questo computer.
- **Online o altro**: un servizio online o un altro programma che parla la stessa lingua. Inserisca l'**Indirizzo**, la **Chiave** e il **Modello**, oppure parta da una delle **Preimpostazioni rapide**. Se l'indirizzo non è su questo computer, StarkLLM avvisa che le Sue domande e i passaggi dei documenti trovati per esse vengono inviati a quel servizio, e la chat lo indica finché è attivo. I servizi online non funzionano mentre l'[interruttore della privacy](help:privacy#levels) è su Offline o Riservato. L'app desktop conserva la chiave nell'archivio chiavi protetto di questo computer e non la mostra più; non fa parte di un backup. Nulla cambia prima che Lei scelga **Salva e usa questa IA**.

Più in basso può regolare con precisione le risposte:

- **Creatività**: valori più alti rendono le risposte più creative, valori più bassi più prevedibili.
- **Varietà di parole**: controlla quanto è varia la scelta delle parole.
- **Risposta più lunga**: la lunghezza massima consentita di una risposta. Lasci il campo vuoto per usare il limite del modello.

Una modifica di questi valori viene salvata subito. **Ripristina** riporta i valori abituali.

## Ricerca web con la propria chiave {#web-search-key}

Per utenti esperti, anch'essa nella parte **Per esperti** e solo nell'app desktop. Può affidare le Sue [ricerche web](help:chat#options) a un servizio di ricerca ufficiale: **Brave Search** o **Mojeek**. Serve una chiave di quel servizio; il link alla sua pagina è nelle impostazioni.

- Quando la **Ricerca web** è attiva, StarkLLM chiede prima a questo servizio. Se la chiave è sbagliata o esaurita, o il servizio non risponde, la chat lo dice e StarkLLM cerca nel web senza la Sua chiave, come prima.
- Il servizio riceve la Sua domanda e la Sua chiave, ma nessun documento e nient'altro della chat. Può addebitarLe un costo. StarkLLM non ci guadagna nulla.
- Le pagine trovate si trovano sotto la risposta. I servizi non permettono di conservarle: quando riaprirà la chat più tardi, ci sarà solo la risposta. Nemmeno un'esportazione della chat le contiene.
- La chiave è custodita nell'archivio chiavi protetto di questo computer. Non viene più mostrata e non fa parte di un backup. **Rimuovi la chiave** la elimina.
- **Prova la chiave** fa una ricerca della parola «test». Non viene inviato nulla finché l'[interruttore della privacy](help:privacy#levels) è su Offline o Riservato.
