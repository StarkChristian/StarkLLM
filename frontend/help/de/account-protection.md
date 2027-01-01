---
title: Konto und Schutz
summary: Ändern Sie Ihr Passwort und verschließen Sie Ihre Dokumente und Chats auf diesem Computer mit dem Schutz, einem Wiederherstellungsschlüssel und einer optionalen Passphrase.
keywords: Konto, Passwort, Passwort ändern, Benutzername, Schutz, Verschlüsselung, verschlüsseln, sperren, entsperren, Wiederherstellungsschlüssel, Passphrase, BitLocker, Sicherheit, Laptop verloren
---

Mit Ihrem Konto melden Sie sich bei StarkLLM an. Der **Schutz** verschließt Ihre Dokumente und den Text, den StarkLLM darüber speichert, sodass jemand, der die Dateien von diesem Computer kopiert, nur unlesbaren Datensalat sieht.

## Ihr Konto {#account}

Öffnen Sie **Einstellungen** > **Konto**.

- **Benutzername** zeigt den Namen, mit dem Sie sich angemeldet haben. Er lässt sich nach der Registrierung nicht mehr ändern.
- Um Ihr Passwort zu ändern, geben Sie unter **Aktuelles Passwort** Ihr bisheriges Passwort ein, dann zweimal unter **Neues Passwort** das neue, und klicken Sie auf **Passwort ändern**. Das neue Passwort braucht mindestens 6 Zeichen.

## Ihre Daten schützen {#protection}

Öffnen Sie **Einstellungen** > **Schutz und Sicherung** > **Schutz**. Der Schutz braucht die Desktop-App, und nur der Administrator dieses StarkLLM kann ihn ändern. Der Schlüssel liegt im Windows-Schlüsselspeicher Ihres Kontos, Sie müssen also nicht jeden Tag ein Passwort eingeben.

### Schutz einschalten

1. Klicken Sie auf **Schutz einschalten**.
2. StarkLLM zeigt einmalig **Ihr Wiederherstellungsschlüssel**. Schreiben Sie ihn auf oder kopieren Sie ihn, und bewahren Sie ihn getrennt von diesem Computer auf. Er ist der einzige Weg zurück, wenn Sie Windows neu installieren oder auf einen neuen Computer umziehen.
3. Setzen Sie das Häkchen bei **Ich habe den Wiederherstellungsschlüssel aufgeschrieben und bewahre ihn sicher auf.** und klicken Sie auf **Weiter**.
4. Unter **Prüfung vor dem Einschalten** nennt StarkLLM, wie viele Dokumente und Texte verschlossen werden. Klicken Sie auf **Jetzt alles verschließen**.
5. Lassen Sie StarkLLM geöffnet, solange es arbeitet. Bricht es ab, starten Sie es neu: Es geht nichts verloren, und Sie können fortfahren.

Vor dem Verschließen legt StarkLLM eine **Sicherheitskopie** seiner Daten an. Wenn Sie geprüft haben, dass sich Ihre Chats und Dokumente öffnen lassen, klicken Sie auf **Sicherheitskopie löschen**.

Der Abschnitt **Was das für Sie bedeutet** zeigt, was geschützt ist und was nicht. Dateien in Ihrem Wissensordner zum Beispiel sind Ihre eigenen Dateien und bleiben, wie sie sind.

### Weitere Optionen

- **Passphrase beim Start**: StarkLLM kann bei jedem Start nach einer Passphrase fragen (mindestens 12 Zeichen). Dann braucht auch jemand, der Ihr geöffnetes Windows-Konto benutzt, die Passphrase. Sie wird nie gespeichert; wenn Sie sie vergessen, öffnet Ihr Wiederherstellungsschlüssel StarkLLM.
- **Verschlossener Suchindex**: **Suchindex verschließen** verbirgt zusätzlich die Suchdaten und die damit gespeicherten Dateinamen. Das braucht mehr Arbeitsspeicher, während StarkLLM läuft.
- **Windows-Laufwerksverschlüsselung (zusätzlich empfohlen)**: Schalten Sie in den Windows-Einstellungen BitLocker oder die Geräteverschlüsselung ein. Sie deckt ab, was StarkLLM nicht kann, etwa Dateinamen und die Programme selbst.

### StarkLLM entsperren

Zeigt **Schutz** den Zustand **Gesperrt**, klicken Sie auf **Mit dem Windows-Schlüsselspeicher entsperren**. Haben Sie eine Passphrase beim Start festgelegt, geben Sie sie ein und klicken Sie auf **Mit Passphrase entsperren**. Auf einem neuen Computer oder in einem neuen Windows-Konto geben Sie Ihren Wiederherstellungsschlüssel ein und klicken auf **Mit Wiederherstellungsschlüssel entsperren**.

> **Hinweis:** Ohne den Wiederherstellungsschlüssel und ohne Ihr Windows-Konto kann niemand die geschützten Dokumente öffnen.

**Schutz ausschalten** schreibt Ihre Dokumente und Chats wieder als gewöhnliche Dateien und gewöhnlichen Text zurück.

## StarkLLM mit Windows Hello sperren {#app-lock}

In der Desktop-App können Sie StarkLLM selbst sperren, damit Ihre Chats und Dokumente verborgen bleiben, wenn jemand anderes an Ihrem Computer sitzt. Standardmäßig ist das aus.

1. Öffnen Sie **Einstellungen** > **Schutz und Sicherung** > **Schutz**.
2. Schalten Sie **StarkLLM mit Windows Hello sperren** ein. Windows Hello öffnet sich und bittet um Bestätigung. Auch zum Ausschalten ist eine Bestätigung nötig.
3. Wählen Sie unter **Wieder sperren nach** **1 Minute**, **5 Minuten**, **15 Minuten** oder **1 Stunde**.

StarkLLM fragt beim Start und nachdem Sie weg waren nach Windows Hello: wenn Sie den Computer die gewählte Zeit nicht benutzt haben oder das Fenster minimiert oder geschlossen war. Wird der Computer gesperrt oder geht in den Ruhezustand, sperrt StarkLLM sofort. Bis Sie bestätigen, bleibt StarkLLM gesperrt; die Schaltfläche auf der Sperrseite fragt erneut.

Solange StarkLLM gesperrt ist, deckt eine Seite mit dem Titel „StarkLLM ist gesperrt“ das ganze Fenster ab: „Ihre Chats und Dokumente bleiben verborgen, bis Sie entsperren.“ Mit **Mit Windows Hello entsperren** geht es weiter. Die App läuft unter der Seite weiter, und nichts von dem, was Sie getippt haben, geht verloren. Ihr gekoppeltes Telefon kann StarkLLM in dieser Zeit nicht benutzen: Es meldet, dass StarkLLM auf dem Computer gesperrt ist und dass Sie es dort entsperren, und es behält eine wartende Frage.

StarkLLM speichert nie Ihre PIN, Ihr Passwort oder Ihren Fingerabdruck; Windows Hello fragt. Ist Windows Hello auf diesem Computer nicht eingerichtet, sagt die Einstellung, wie das geht, und bleibt aus. Diese Sperre verbirgt StarkLLM und hält Ihr Telefon aus; sie verschlüsselt nichts. Das Verschlüsseln Ihrer Daten ist der **Schutz**, der oben beschrieben ist. Funktioniert Windows Hello nicht mehr, während StarkLLM gesperrt ist, sperren Sie den Computer (Windows-Taste + L) und melden Sie sich wieder bei Windows an: StarkLLM öffnet sich.
