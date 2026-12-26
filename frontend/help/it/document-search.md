---
title: Impostazioni della ricerca nei documenti
summary: Regoli il modo in cui StarkLLM trova i passaggi giusti nei Suoi documenti e aggiunga il reranker facoltativo per risultati di ricerca migliori.
keywords: ricerca nei documenti, impostazioni di ricerca, recupero, RAG, ricerca ibrida, ricerca per parole chiave, riscrittura della domanda, compressione del contesto, reranker, passaggi, risposte migliori
---

Prima di rispondere a una domanda sui Suoi documenti, StarkLLM vi cerca i passaggi più adatti e li passa al modello di IA. Questa pagina Le permette di regolare tale ricerca. Le impostazioni standard vanno bene per la maggior parte delle persone.

## Impostazioni di ricerca {#rag}

Apra **Impostazioni** > **Documenti e lettere** > **Ricerca nei documenti**. Apra la parte **Per esperti**. Tutti gli interruttori sono attivi finché non li modifica:

- **Cercare per parole e per significato**: combina una ricerca per significato con una ricerca delle Sue parole esatte. Aiuta con nomi, numeri e parole rare.
- **Riformulare la domanda**: il modello di IA scrive alcune altre versioni della Sua domanda, così vengono trovati anche passaggi formulati diversamente. Richiede un po' di tempo in più. Non viene usata mentre la ricerca web è attiva.
- **Tralasciare le frasi ripetute**: rimuove le frasi che compaiono più di una volta nei passaggi trovati, prima che arrivino al modello di IA.

Una modifica vale subito. Queste impostazioni sono salvate su questo computer e valgono per le Sue prossime domande.

Se su un computer meno recente le risposte arrivano lentamente, provi a disattivare **Riformulare la domanda**. Se nelle risposte mancano fatti presenti nei Suoi documenti, controlli che **Cercare per parole e per significato** sia attiva.

## Il reranker {#reranker}

In alto nella pagina trova **Ricerca migliore con un reranker (facoltativo)**. Un reranker è un secondo passaggio di ricerca su questo computer: un piccolo modello che comprende molte lingue legge i passaggi migliori insieme alla Sua domanda e mette per primi quelli più adatti.

1. Scelga **Scarica** (il pulsante mostra la dimensione). Serve una sola volta e funziona solo mentre l'[interruttore della privacy](help:privacy#levels) è su Connesso.
2. Quando è pronto, la pagina indica **Installato e in uso** e mostra quanto è durata l'ultima ricerca.

Dopo il download, il reranker funziona completamente offline e non viene inviato nulla su di Lei o sui Suoi documenti. Senza reranker, la ricerca funziona esattamente come prima.

Se in quel momento il computer è troppo lento per il reranker, StarkLLM cerca senza di esso e riprova più tardi. Se non può essere avviato, la pagina lo indica: scelga **Rimuovi** e lo scarichi di nuovo. **Rimuovi** lo elimina anche se non lo desidera più.

> **Nota:** Il reranker è condiviso da tutti gli account di questo computer. Solo il proprietario del computer (un account amministratore) può scaricarlo o rimuoverlo.

Per le cartelle in cui si cerca, veda [Base di conoscenza](help:knowledge-base#kb).
