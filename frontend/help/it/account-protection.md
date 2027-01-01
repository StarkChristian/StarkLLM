---
title: Account e protezione
summary: Cambi la password e blocchi i Suoi documenti e le chat su questo computer con la Protezione, una chiave di ripristino e una passphrase facoltativa.
keywords: account, password, cambiare password, nome utente, protezione, crittografia, cifratura, bloccare, sbloccare, chiave di ripristino, passphrase, BitLocker, sicurezza, portatile perso
---

Il Suo account è il modo in cui accede a StarkLLM. La **Protezione** blocca i Suoi documenti e il testo che StarkLLM conserva su di essi, così chi copia i file da questo computer vede solo dati illeggibili.

## Il Suo account {#account}

Apra **Impostazioni** > **Account**.

- **Nome utente** mostra il nome con cui ha effettuato l'accesso. Non può essere cambiato dopo la registrazione.
- Per cambiare la password, inserisca la **Password attuale**, poi due volte la **Nuova password** e clicchi su **Cambia password**. La nuova password deve avere almeno 6 caratteri.

## Proteggere i Suoi dati {#protection}

Apra **Impostazioni** > **Protezione e backup** > **Protezione**. La protezione richiede l'app desktop e solo l'amministratore di questo StarkLLM può modificarla. La chiave è conservata nell'archivio chiavi di Windows del Suo account, quindi non deve digitare una password ogni giorno.

### Attivare la protezione

1. Clicchi su **Attiva la protezione**.
2. StarkLLM mostra **La Sua chiave di ripristino** una sola volta. La annoti o la copi e la conservi lontano da questo computer. È l'unico modo per rientrare se reinstalla Windows o passa a un nuovo computer.
3. Spunti **Ho annotato la chiave di ripristino e la conservo in un luogo sicuro** e clicchi su **Continua**.
4. In **Verifica prima dell'attivazione** StarkLLM indica quanti documenti e testi verranno bloccati. Clicchi su **Blocca tutto ora**.
5. Tenga StarkLLM aperto mentre lavora. Se si interrompe, lo avvii di nuovo: non si perde nulla e può continuare.

Prima del blocco, StarkLLM conserva una **Copia di sicurezza** dei suoi dati. Dopo aver verificato che le chat e i documenti si aprono, clicchi su **Elimina la copia di sicurezza**.

La sezione **Cosa significa per Lei** elenca che cosa è protetto e che cosa no. I file nella cartella della Base di conoscenza, per esempio, sono file Suoi e restano come sono.

### Altre opzioni

- **Passphrase all'avvio**: StarkLLM può chiedere una passphrase (di almeno 12 caratteri) a ogni avvio. Così anche chi usa il Suo account Windows aperto ha bisogno della passphrase. Non viene mai salvata; se la dimentica, la chiave di ripristino apre StarkLLM.
- **Indice di ricerca bloccato**: **Blocca l'indice di ricerca** nasconde anche i dati di ricerca e i nomi dei file salvati con essi. Mentre StarkLLM è in esecuzione richiede più memoria.
- **Crittografia delle unità di Windows (consigliata anche questa)**: attivi BitLocker o la crittografia del dispositivo nelle Impostazioni di Windows. Copre ciò che StarkLLM non può proteggere, come i nomi dei file e i programmi stessi.

### Sbloccare StarkLLM

Se **Protezione** mostra **Bloccato**, clicchi su **Sblocca con l'archivio chiavi di Windows**. Se ha impostato una passphrase all'avvio, la inserisca e clicchi su **Sblocca con la passphrase**. Su un nuovo computer o con un nuovo account Windows, inserisca la chiave di ripristino e clicchi su **Sblocca con la chiave di ripristino**.

> **Nota:** Senza la chiave di ripristino e senza il Suo account Windows, nessuno può aprire i documenti protetti.

**Disattiva la protezione** riscrive i Suoi documenti e le chat come normali file e testo.

## Bloccare StarkLLM con Windows Hello {#app-lock}

Nell’app per il desktop può bloccare StarkLLM stesso, così le Sue chat e i Suoi documenti restano nascosti quando qualcun altro si siede al Suo computer. È disattivato in origine.

1. Apra **Impostazioni** > **Protezione e backup** > **Protezione**.
2. Attivi **Blocca StarkLLM con Windows Hello**. Si apre Windows Hello e Le chiede di confermare. Anche per disattivarlo serve una conferma.
3. Sotto **Blocca di nuovo dopo** scelga **1 minuto**, **5 minuti**, **15 minuti** oppure **1 ora**.

StarkLLM chiede Windows Hello all’avvio e dopo che Lei si è assentato: quando non ha usato il computer per il tempo scelto o la finestra era ridotta a icona o chiusa. Quando il computer viene bloccato o va in stop, StarkLLM si blocca subito. Finché non conferma, StarkLLM resta bloccato; il pulsante nella pagina di blocco lo chiede di nuovo.

Finché StarkLLM è bloccato, una pagina con il titolo «StarkLLM è bloccato» copre tutta la finestra: «Chat e documenti restano nascosti fino allo sblocco.» Prema **Sblocca con Windows Hello** per proseguire. L’app continua a funzionare sotto la pagina e nulla di ciò che ha scritto va perso. Il telefono abbinato in questo tempo non può usare StarkLLM: segnala che StarkLLM sul computer è bloccato e che va sbloccato lì, e conserva una domanda in attesa.

StarkLLM non conserva mai il Suo PIN, la Sua password o la Sua impronta; è Windows Hello a chiedere. Se Windows Hello non è impostato su questo computer, l’impostazione spiega come farlo e resta disattivata. Questo blocco nasconde StarkLLM e tiene fuori il telefono; non cifra nulla. La cifratura dei Suoi dati è la **Protezione** descritta sopra. Se Windows Hello smette di funzionare mentre StarkLLM è bloccato, blocchi il computer (tasto Windows + L) e acceda di nuovo a Windows: StarkLLM si apre.
