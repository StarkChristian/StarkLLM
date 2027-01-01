---
title: Dokumente
summary: Fügen Sie Briefe, Scans, Fotos und Aufnahmen zu einem Arbeitsbereich hinzu, verwalten Sie sie und nehmen Sie eine Besprechung auf diesem Computer auf.
keywords: Dokumente, hochladen, Datei hinzufügen, Brief, Scan, Foto, PDF, Word, Aufnahme, Audio, Besprechung, Meeting, Protokoll, Transkript, neu indexieren, Dokumentzustand, löschen, Webseite, YouTube, Notiz
---

Dokumente sind die Briefe, Scans, Fotos und Dateien, die StarkLLM für Sie liest. Jedes Dokument gehört zu einem Arbeitsbereich. StarkLLM liest es auf diesem Computer und kann danach Fragen dazu beantworten.

## Ein Dokument hinzufügen {#add}

Sie können Dateien auf mehreren Wegen hinzufügen:

- Drücken Sie in der **Übersicht** auf **Brief oder Dokument hinzufügen**.
- Drücken Sie im Chat auf **+** und dann auf **Datei hinzufügen**.
- Ziehen Sie Dateien an eine beliebige Stelle des StarkLLM-Fensters.
- Drücken Sie in **Dokumente verwalten** auf **Dateien hochladen**.
- Klicken Sie in Windows mit der rechten Maustaste auf eine Datei und wählen Sie **Öffnen mit** und dann **StarkLLM**. Siehe [Mit StarkLLM öffnen](help:documents#open-with).

Die Dateien kommen in den geöffneten Arbeitsbereich.

StarkLLM liest PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), EPUB, Text, Markdown, CSV, HTML, JSON, XML und Logdateien sowie Bilder (PNG, JPEG, WebP, TIFF). Eine Datei darf bis zu 100 MB groß sein.

Eine gespeicherte E-Mail (.eml-Datei) können Sie wie jede andere Datei hinzufügen. Ihre Anhänge werden mitgelesen und erscheinen als eigene Dokumente.

Aufnahmen wie MP3, M4A, WAV, OGG, FLAC, MP4, MOV oder WebM werden auf diesem Computer mit Zeitangaben als Text festgehalten. Eine Aufnahme darf bis zu 500 MB groß und vier Stunden lang sein.

Während eine Datei gelesen wird, können Sie weiterchatten.

## Ihre Dokumente verwalten {#manage}

Öffnen Sie im Chat in der Seitenleiste den Abschnitt **Dokumente** und drücken Sie auf **Dokumente verwalten**. Das Fenster **Dokumente des Arbeitsbereichs** listet jedes Dokument dieses Arbeitsbereichs auf.

- Tippen Sie in **Dokumente nach Namen suchen…** oder nutzen Sie die Reiter (**Dateien**, **Web**, **YouTube**, **GitHub**, **Notizen**), um ein Dokument zu finden.
- Jedes Dokument zeigt seinen Zustand, zum Beispiel **Indexiert** (bereit), **Fehlgeschlagen** oder **Fehlt**.
- Wählen Sie ein Dokument aus, um seine Details und den Text zu sehen, den StarkLLM gelesen hat.

Für das ausgewählte Dokument können Sie:

- **Öffnen**: es Seite für Seite ansehen, darin suchen oder auf **Originaldatei herunterladen** drücken.
- **Dokumentzustand**: sehen, was StarkLLM lesen konnte und was möglicherweise fehlt.
- **Neu indexieren**: die Datei erneut lesen und die Suche aktualisieren.
- **In den Papierkorb** oder **Endgültig löschen**: siehe [Papierkorb](help:documents#trash).

Sie können auch **+ Webseite**, **+ YouTube-Video**, **+ GitHub-Repository** und **+ Neue Notiz** hinzufügen. Die ersten drei brauchen das Internet und funktionieren daher nur, wenn der Datenschutz-Schalter auf **Verbunden** steht.

## Tabellen in einer PDF-Datei {#tables}

Hat eine PDF-Datei eine Tabelle mit Linien, kann StarkLLM sie als Tabelle zeigen und als Datei speichern.

1. Wählen Sie in **Dokumente verwalten** die PDF-Datei aus und drücken Sie auf **Öffnen**.
2. Drücken Sie oben auf **Tabellen**. Die Zahl daneben sagt, wie viele Tabellen gefunden wurden. **Text** zeigt wieder die Seite.
3. Die Spalten haben Buchstaben und die Zeilen Nummern, wie in einer Tabellenkalkulation. **Als CSV herunterladen** oder **Als Excel (XLSX) herunterladen** speichert eine Tabelle, **Alle Tabellen als Excel (XLSX)** speichert alle in einer Datei.

Eine Antwort zu einem Wert aus einer Tabelle nennt die Zelle, zum Beispiel „Tabelle 1, B2“: Spalte B, Zeile 2. So finden Sie den Wert in der Tabelle und können ihn prüfen.

Bei einer PDF-Datei, die Sie vor Version 2.9.0 hinzugefügt haben, drücken Sie einmal auf **Neu indexieren**, damit Antworten die Zellen nennen können. Eine Tabelle ohne Linien wird als einfacher Text gelesen.

## Mit StarkLLM öffnen {#open-with}

In der Desktop-App unter Windows können Sie eine Datei direkt aus ihrem Ordner öffnen: Klicken Sie mit der rechten Maustaste darauf und wählen Sie **Öffnen mit** und dann **StarkLLM**. Das geht mit PDF, Word (.docx), Text, Markdown und Bildern bis 100 MB. StarkLLM zeigt den Namen der Datei und fragt; vorher wird nichts gelesen oder hinzugefügt.

- **Hinzufügen und fragen**: Eine Kopie kommt in den Arbeitsbereich, den Sie wählen. Sie finden sie dort und in späteren Antworten wieder.
- **Nur fragen**: Sie fragen in diesem Fenster nach der Datei. Weder die Datei noch die Antworten werden aufbewahrt, und gelesen wird sie nur auf diesem Computer. Von einer langen Datei benutzt StarkLLM den Anfang und die Teile, die zu Ihrer Frage passen; um alles zu durchsuchen, fügen Sie sie hinzu.

Eine Datei von einem anderen Computer oder aus dem Netzwerk kopieren Sie bitte zuerst auf diesen Computer.

## Papierkorb {#trash}

Gelöschte Chats und Dokumente kommen zuerst in den Papierkorb. Ein Dokument löschen Sie in **Dokumente verwalten**, in seiner Zeile im Posteingang oder in seiner Vorschau, einen Chat in der Seitenleiste. War es ein Versehen, drücken Sie gleich auf **Rückgängig**.

Der Knopf **Papierkorb** unten in der Seitenleiste zeigt, was dort liegt und seit wann. Was im Papierkorb liegt, ist noch auf diesem Computer, aber StarkLLM benutzt es nicht: nicht in Listen, Suche oder Antworten, nicht für Fristen und nicht auf Ihrem Handy.

- **Wiederherstellen** bringt einen Chat oder ein Dokument zurück, mit allem, was Sie dazu festgelegt haben.
- **Endgültig löschen** und **Papierkorb leeren** entfernen es von diesem Computer, und was StarkLLM davon gespeichert hat, wird überschrieben. StarkLLM fragt vorher; das kann nicht rückgängig gemacht werden. Frühere Sicherungen können es noch enthalten.
- Aus dem Papierkorb wird nichts von selbst gelöscht: Nur Sie leeren ihn.

Haben Sie aus einem Chat etwas im Langzeitgedächtnis gespeichert, fragt StarkLLM, bevor es den Chat endgültig löscht: **Im Gedächtnis behalten** oder **Auch vergessen**. Jedes Konto sieht nur seinen eigenen Papierkorb. Ein Chat, den Sie auf dem Handy löschen, kommt in den Papierkorb auf dem Computer. In einem gemeinsamen Arbeitsbereich zeigt die Liste der Aktivitäten „ein gelöschtes Dokument“ statt des Namens eines endgültig gelöschten Dokuments. Der erste Start nach einem Update kann einige Minuten dauern: StarkLLM schreibt seine Daten einmal neu, nachdem es eine Kopie davon angelegt hat, und der Startbildschirm sagt das.

## Eine Besprechung aufnehmen {#meeting}

1. Drücken Sie in **Dokumente verwalten** auf **Besprechung aufnehmen**.
2. Wählen Sie den **Arbeitsbereich für das Dokument**.
3. In der Desktop-App unter Windows können Sie das Häkchen bei **Auch den Ton dieses Computers aufnehmen (ein Online-Gespräch auf diesem Computer)** setzen.
4. Sagen Sie allen, dass Sie aufnehmen, und setzen Sie dann das Häkchen bei **Ich bestätige, dass alle Teilnehmenden dieser Besprechung der Aufnahme zugestimmt haben.**
5. Drücken Sie auf **Aufnahme starten**. Nutzen Sie bei Bedarf **Pausieren** und **Weiter**, dann **Beenden und als Text festhalten**.

Die Aufnahme wird alle 15 Sekunden gespeichert. Wurde sie unterbrochen, bietet das Fenster beim nächsten Mal **Als Text festhalten** an. Die schriftliche Besprechung erscheint dann als Dokument im Arbeitsbereich.

Wählen Sie die Besprechung in **Dokumente verwalten** aus und drücken Sie auf **Besprechung zusammenfassen**, um **Entscheidungen**, **Offene Punkte** und **Aufgaben** zu erhalten. Prüfen Sie jede Aufgabe und drücken Sie auf **In die Liste aufnehmen**, um sie in die Fristenliste des Posteingangs zu übernehmen, oder auf **Überspringen**. **Aufnahme löschen, Text behalten** entfernt die Aufnahme, behält aber den Text.

> **Hinweis:** Alles bleibt auf diesem Computer: die Aufnahme, der Text und die Zusammenfassung.

## Einen Brief übersetzen {#translate}

Um einen ganzen Brief in Ihrer eigenen Sprache zu lesen, öffnen Sie ihn in der Vorschau und drücken **Übersetzen**. Das Original und eine Übersetzung in einfachen Worten, in der Sprache von StarkLLM, stehen nebeneinander, Absatz für Absatz. Für Persisch und Arabisch läuft die Übersetzung von rechts nach links.

- Ein langer Text geht in Teilen an das Modell. Ein Balken zeigt, wie viele fertig sind, zum Beispiel „Übersetze: 3 von 8 Teilen“. **Stoppen** oder das Schließen der Ansicht beendet es; was übersetzt ist, bleibt.
- Nach jedem Teil prüft StarkLLM jeden Absatz: Beträge, Daten, Uhrzeiten, IBANs, Aktenzeichen, Namen nach einem Titel, Firmennamen mit Rechtsform, E-Mail- und Webadressen müssen in der Übersetzung stehen wie im Original. Ein Absatz, der durchfällt oder den das Modell ausgelassen hat, wird einmal einzeln neu angefragt. Ist er dann noch falsch, steht darunter „Bitte im Original prüfen: …“ mit den Werten. Es wird nichts geraten.
- Eine Zeile ohne Wörter, etwa eine Kontonummer, wird ohne das Modell kopiert.

**Übersetzung kopieren** kopiert die Übersetzung; Sie können sie auch als Word oder PDF speichern. Sie trägt den Hinweis „Maschinelle Übersetzung in einfachen Worten. Es gilt das Original.“ **Neu übersetzen** beginnt von vorn.

Nur ein Modell, das auf diesem Computer läuft, übersetzt, nie ein Cloud-Modell. Ohne ein solches lesen Sie „Zum Übersetzen braucht es ein Modell, das auf diesem Computer läuft.“ Von der Übersetzung wird nichts gespeichert.

## Ein PDF-Formular ausfüllen {#forms}

Öffnen Sie ein PDF-Formular im Betrachter: Seine Felder stehen unter **Felder dieses Formulars**. Wählen Sie ein Feld und drücken Sie auf **Was trage ich hier ein?**, um es in einfachen Worten erklären zu lassen. Im Zweifel fragen Sie das Amt, das Ihnen das Formular geschickt hat.

Drücken Sie auf **Ausfüllen**, damit StarkLLM Werte vorschlägt. Es schlägt nur dort einen Wert vor, wo es ihn aus Ihrem Gedächtnis hat, und sagt, woher er kommt, zum Beispiel „Aus Ihrem Gedächtnis: …“. Wo es nichts weiß, steht im Feld „Nicht bekannt: bitte eintippen“. Steuer-, Versicherungs-, Ausweis- und Bankangaben setzt es nie von selbst ein: Sie erscheinen als „Bitte prüfen: …“, und Sie drücken auf **Übernehmen**, um einen Wert zu übernehmen. Ein Feld, das zu einer anderen Person gehört, zeigt „Gehört zu einer anderen Person: bitte eintippen“. Sie können jeden Wert ändern. Im Original wird nichts verändert, und Unterschriften werden nie ausgefüllt. **Ausgefüllte Kopie speichern** speichert das Ergebnis als neues Dokument, **Ausgefüllte Kopie öffnen** zeigt es. Das Ausfüllen eines Formulars bleibt auf diesem Computer: Die Erklärung kommt vom KI-Modell auf diesem Computer, auch wenn in den Einstellungen ein Online-Dienst gewählt ist, und die übrigen Schritte verwenden kein KI-Modell.

### Für das nächste Formular merken {#form-memory}

Nach **Ausgefüllte Kopie speichern** listet das Formular auf, was Sie über sich selbst eingetippt haben, unter **Für das nächste Formular merken?**. Jede Zeile ist kurz und verwendet die Worte des Formulars, zum Beispiel „Geburtsdatum: 12.08.1964“.

- Alle Zeilen sind angekreuzt. Nehmen Sie das Häkchen bei allem weg, was Sie nicht behalten möchten. Gespeichert wird erst, wenn Sie auf **Angekreuzte merken** drücken.
- Ausweis-, Steuer- und Versicherungsnummern, Bankangaben (IBAN), Felder zu anderen Personen und Werte, die aus Ihrem Gedächtnis stammen, werden nie angeboten.
- Ist das Gedächtnis ausgeschaltet (**Gedächtnis verwenden**), wird nichts angeboten.
- Eine gemerkte Zeile ist ein ganz normaler Eintrag im Gedächtnis. Sie sehen sie unter **Langzeitgedächtnis** (siehe [Langzeitgedächtnis](help:memory#memory)) und können sie dort mit **Eintrag löschen** entfernen. Das nächste Formular schlägt sie vor.

### Das Formular drucken {#form-print}

Drücken Sie auf **Drucken**, um das Formular mit den Werten zu drucken, die Sie in den Feldern sehen, auch bevor Sie eine Kopie speichern. StarkLLM erstellt die Seiten auf diesem Computer und öffnet das Druckfenster Ihres Systems. Die Seiten bleiben während des Druckens im Speicher des Fensters und werden danach verworfen; dafür wird keine Datei angelegt. Es werden höchstens die ersten 50 Seiten gedruckt. Hat das Formular mehr, steht dort „Nur die ersten 50 Seiten werden gedruckt.“
