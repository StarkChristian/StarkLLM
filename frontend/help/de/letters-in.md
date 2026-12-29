---
title: Briefe, Scans und E-Mail
summary: Lesen Sie Fotos und Scans in Ihrer Sprache, übernehmen Sie Briefe aus einem Scanner-Ordner oder aus E-Mails und tragen Sie Ihre Angaben für Antwortbriefe ein.
keywords: OCR, Texterkennung, Scan, Scanner, Foto, Bild, Lesesprache, überwachter Ordner, Scanner-Ordner, E-Mail, Mail, IMAP, Gmail, App-Passwort, Anhänge, Briefe, Antwortbrief, Adresse, Absender
---

StarkLLM kann Briefe lesen, die Sie fotografieren oder scannen, und neue Briefe von selbst aus einem Ordner oder aus E-Mails abholen. Alle diese Seiten finden Sie unter **Einstellungen** > **Dokumente und Briefe**.

## Fotos und Scans lesen {#ocr}

Öffnen Sie **Fotos und Scans lesen**. StarkLLM liest Fotos und Scans auf diesem Computer. Zehn Sprachen sind im Programm enthalten: Englisch, Chinesisch, Spanisch, Arabisch, Französisch, Deutsch, Japanisch, Türkisch, Persisch und Italienisch. Bis Sie selbst wählen, sind Englisch, Deutsch und die Sprache der App angehakt.

1. Setzen Sie Häkchen bei den Sprachen Ihrer Briefe, höchstens vier gleichzeitig. Mehr Sprachen machen das Lesen langsamer und unsicherer.
2. Ist eine Sprache nicht installiert, wählen Sie daneben zuerst **Herunterladen**. Nur dieser Download nutzt das Internet, und es wird nichts über Sie oder Ihre Dokumente gesendet.
3. Wählen Sie **Sprachen speichern**.

Ein bereits gelesenes Dokument wird erst nach **Neu indexieren** erneut gelesen. Scheint ein Brief in einer Sprache zu sein, die nicht eingeschaltet ist, zeigt das Dokument eine Schaltfläche wie **Spanisch einschalten** oder **Polnisch herunterladen**.

Am besten lesbar ist ein scharfes, gerades Foto bei gutem Licht. Arabische und persische Briefe werden weniger zuverlässig gelesen als englische und deutsche: Bitte vergleichen Sie Namen, Beträge und Daten mit dem Brief.

Lässt sich der Text nicht erkennen, liest ein KI-Modell das Bild, und StarkLLM übernimmt daraus keine Daten, Beträge oder Fristen.

Wenn die Zahlen einer Antwort aus einem Foto oder Scan stammen können, steht unter der ersten Antwort dazu und im Fenster mit den Quellen eine Zeile: „Aus einem Bild gelesen: Bitte prüfen Sie Beträge, Datumsangaben und Nummern am Original.“ Bitte tun Sie das bei allem, was wichtig ist: Eine falsch gelesene Zahl sieht genauso aus wie eine richtige.

> **Hinweis:** Nur der Administrator dieses StarkLLM (sein erstes Konto) kann Sprachen hinzufügen oder auswählen, welche gelesen werden.

## Briefe aus einem Ordner {#folder}

Öffnen Sie **Briefe aus einem Ordner**, um einen Ordner zu überwachen, zum Beispiel den, in den Ihr Scanner speichert.

1. Geben Sie den **Ordner** ein, oder verwenden Sie in der Desktop-App **Ordner wählen…**.
2. Wählen Sie den **Arbeitsbereich**, in dessen Posteingang die Briefe kommen.
3. Setzen Sie bei Bedarf Häkchen bei **Auch die Dateien übernehmen, die jetzt schon im Ordner sind** und **Übernommene Dateien in einen Unterordner „imported“ verschieben**. Ohne die zweite Option bleiben Ihre Dateien, wo sie sind.
4. Wählen Sie **Ordner hinzufügen**.

PDFs, Bilder und Word-Dateien, die direkt in diesem Ordner liegen, werden übernommen (Dateien über 100 MB nicht). Briefe, die eintreffen, während StarkLLM geschlossen ist, werden beim nächsten Start übernommen. **Verlauf der Übernahmen** listet jede Datei auf (**Erneut versuchen** wiederholt eine fehlgeschlagene); **Nicht mehr beobachten** entfernt einen Ordner.

## Briefe aus E-Mails {#mail}

Öffnen Sie **Briefe aus E-Mails**. StarkLLM nimmt die Anhänge (PDF, Bilder, Word) neuer E-Mails und fügt sie einem Arbeitsbereich hinzu. Es liest nur: Es verschiebt, löscht oder sendet nie eine E-Mail, und der Text der E-Mail wird nicht gespeichert. Konten lassen sich nur in der Desktop-App hinzufügen, die das Passwort im Windows-Schlüsselspeicher aufbewahrt.

1. Wählen Sie **E-Mail-Konto hinzufügen**.
2. Geben Sie **Mailserver (IMAP)**, **Verschlüsselung**, **Port**, **Benutzername**, **Passwort oder App-Passwort** und den **Arbeitsbereich** ein. Für Gmail verwenden Sie ein App-Passwort. Outlook.com und Microsoft 365 lassen sich noch nicht verwenden.
3. Ändern Sie bei Bedarf **Zu überwachende Ordner** (**Ordner anzeigen** listet sie auf), die Filter für Absender und Betreff und **Abfrage alle (Minuten)**.
4. Wählen Sie **Konto speichern**.

Übernommen werden nur E-Mails, die nach dem Hinzufügen des Kontos eintreffen. **Ältere Nachrichten importieren** holt frühere ab einem Tag Ihrer Wahl. **Jetzt abrufen** prüft sofort. **Importierte E-Mails als gelesen markieren** ist anfangs ausgeschaltet, sodass sich in Ihrem Postfach nichts ändert. Solange der vollständige Offline-Modus eingeschaltet ist, werden keine E-Mails abgerufen.

## Ihre Angaben für Briefe {#details}

Öffnen Sie **Ihre Angaben für Briefe** und füllen Sie **Vor- und Nachname**, **Straße und Hausnummer**, **Postleitzahl**, **Ort** und, wenn Sie möchten, **Land (freiwillig)** aus. Wählen Sie **Speichern**. Antwortbriefe aus dem [Posteingang](help:inbox-deadlines#inbox) verwenden diese Angaben als Absender. Sie werden nur auf diesem Computer gespeichert, verschlüsselt, wenn der Schutz eingeschaltet ist. StarkLLM verschickt nie Briefe.
