---
title: Sicherung und Wiederherstellung
summary: Erstellen Sie eine verschlüsselte Sicherung aller Dokumente, Chats und Einstellungen, sichern Sie automatisch jede Woche und stellen Sie eine Sicherung wieder her.
keywords: Sicherung, sichern, Backup, wiederherstellen, Wiederherstellung, verschlüsselte Sicherung, automatische Sicherung, Passphrase, USB-Stick, USB-Laufwerk, NAS, Cloud-Ordner, starkbackup, zip, Kopie, Daten retten
---

Eine Sicherung ist eine einzige Datei mit all Ihren Dokumenten, Chats und Einstellungen. Bewahren Sie sie auf einem USB-Laufwerk, einem NAS oder in einem Cloud-Ordner auf, getrennt von diesem Computer. Sicherungen erstellen Sie unter **Einstellungen** > **Schutz und Sicherung** > **Sicherung und Wiederherstellung**. Nur der Administrator dieses StarkLLM kann Sicherungen erstellen oder wiederherstellen.

## Sicherungen erstellen und wiederherstellen {#backup}

### Eine verschlüsselte Sicherung erstellen

1. Geben Sie unter **Verschlüsselte Sicherung** zweimal eine Passphrase mit mindestens 12 Zeichen ein.
2. Klicken Sie auf **Sicherung erstellen**. StarkLLM erstellt die Sicherung und prüft sie sofort: Es stellt sie in einem temporären Ordner wieder her und vergleicht sie mit Ihren Daten.
3. Ist die Prüfung bestanden, klicken Sie auf **Sicherungsdatei speichern…** und wählen, wo sie aufbewahrt werden soll.

Schreiben Sie die Passphrase auf. Wenn Sie sie verlieren, kann niemand die Sicherung öffnen, auch wir nicht.

Sie können eine Sicherung erstellen, während StarkLLM noch Dokumente einliest. Wird der Suchindex gerade benutzt, steht auf der Seite, dass keine Sicherung erstellt wurde: Versuchen Sie es etwas später noch einmal. Steht dort, dass der Suchindex offenbar beschädigt ist, schließen Sie StarkLLM vollständig und öffnen Sie es erneut: Dann prüft es den Suchindex und versucht, ihn zu reparieren. Schlägt das fehl, wird die verschlüsselte Sicherung ohne den Suchindex erstellt, und die Seite sagt das: Dokumente, Chats und Einstellungen sind darin, gespeicherte Erinnerungen nicht. Damit der Suchindex wieder funktioniert, stellen Sie diese Sicherung wieder her: StarkLLM liest dann alle Dokumente neu ein, das kann eine Weile dauern. Eine Sicherung ohne Suchindex trägt „-no-index“ im Dateinamen, und die automatische Sicherung behält immer die neueste vollständige Kopie.

### Automatisch sichern

In der Desktop-App erstellt die **Automatische Sicherung** einmal pro Woche eine verschlüsselte Sicherung in einem Ordner Ihrer Wahl und prüft sie.

1. Klicken Sie unter **Automatische Sicherung einschalten** auf **Ordner wählen…** und wählen Sie den Ordner, zum Beispiel auf einem USB-Laufwerk oder in einem Netzwerkordner.
2. Legen Sie unter **Kopien behalten** fest, wie viele Sicherungen aufbewahrt werden. Gibt es mehr, werden die ältesten Sicherungsdateien von StarkLLM ersetzt. Alles andere im Ordner bleibt unberührt.
3. Geben Sie zweimal eine Passphrase ein und klicken Sie auf **Automatische Sicherung einschalten**.

Die Passphrase wird verschlossen im Windows-Schlüsselspeicher Ihres Kontos aufbewahrt, damit StarkLLM Sicherungen erstellen kann, ohne nachzufragen. Schreiben Sie sie trotzdem auf: Nach einer Neuinstallation von Windows oder auf einem anderen Computer brauchen Sie sie, um die Sicherungen zu öffnen. Ein Cloud-Ordner ist in Ordnung, denn die Sicherungsdatei ist verschlüsselt.

Die Seite zeigt die letzte und die nächste Sicherung. **Jetzt sichern** erstellt sofort eine, **Ausschalten** beendet die wöchentlichen Sicherungen. Schlägt eine Sicherung fehl, zum Beispiel weil das USB-Laufwerk nicht angeschlossen ist, nennt die Seite den Grund, und StarkLLM versucht es später erneut.

### Eine Sicherungsdatei prüfen

Wählen Sie unter **Sicherungsdatei prüfen** eine Sicherungsdatei, geben Sie ihre Passphrase ein und klicken Sie auf **Sicherung prüfen**. StarkLLM entpackt sie in einen temporären Ordner und prüft sie. Ihre Daten werden nicht verändert.

### Aus einer Sicherung wiederherstellen

> **Hinweis:** Die Wiederherstellung ersetzt alle Ihre aktuellen Dokumente, Chats und Einstellungen durch die Sicherung.

1. Wählen Sie unter **Aus einer Sicherung wiederherstellen** die Sicherungsdatei und geben Sie ihre Passphrase ein.
2. Setzen Sie das Häkchen bei **Ich verstehe, dass dies meine aktuellen Daten ersetzt.** und klicken Sie auf **Wiederherstellen**.
3. StarkLLM prüft die Datei zuerst. Eine beschädigte oder veränderte Datei oder eine falsche Passphrase wird abgelehnt, und nichts ändert sich.
4. Wenn StarkLLM Sie darum bittet, schließen Sie es vollständig und öffnen Sie es erneut, um die Wiederherstellung abzuschließen.

Ihre Daten von vor der Wiederherstellung werden auf diesem Computer beiseitegelegt. Wenn Sie die wiederhergestellten Daten geprüft haben, klicken Sie auf **Alte Daten löschen**. Ist der Schutz eingeschaltet, zeigt StarkLLM möglicherweise **Neuer Wiederherstellungsschlüssel für diesen Computer** an: Schreiben Sie ihn auf, er wird nur einmal angezeigt.

### Ältere Sicherungen (.zip)

**Ältere Sicherung (.zip)** erstellt und lädt die frühere Art von Sicherung, ohne Passphrase, mit **Sicherung herunterladen** und **Sicherung (.zip) auswählen**. Das Wiederherstellen einer solchen Datei überschreibt alle Ihre aktuellen Daten und lässt sich nicht rückgängig machen. Verwenden Sie besser die verschlüsselte Sicherung. Bewahren Sie eine solche Datei so vertraulich auf wie Ihre Dokumente.
