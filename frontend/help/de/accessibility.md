---
title: Tastatur, Screenreader und Farben
summary: StarkLLM nur mit der Tastatur, mit einem Screenreader und bei hohem Kontrast nutzen: was die App dafür tut.
keywords: Barrierefreiheit, Tastatur, Screenreader, NVDA, Narrator, VoiceOver, Tab, Fokus, hoher Kontrast, Kontrast, Schriftgröße
---

StarkLLM lässt sich ohne Maus und mit einem Screenreader benutzen. Diese Seite sagt, was Sie erwarten können. Die Tasten stehen unter [Suche und Tastenkürzel](help:search#shortcuts). Nicht jeder Screenreader und nicht jede Einrichtung wurde ausprobiert: Wenn etwas für Sie schwierig ist, sagen Sie es uns bitte ([Eine Frage oder einen Vorschlag senden](help:support#support)).

## Nur mit der Tastatur {#keyboard}

- Mit `Tab` und `Shift+Tab` springen Sie von Schaltfläche zu Schaltfläche und von Feld zu Feld. Was den Fokus hat, ist umrandet.
- Ein Fenster bleibt vorn, solange es offen ist: `Tab` verlässt es nicht. `Esc` schließt nur das oberste Fenster, und der Fokus geht zurück zu der Schaltfläche, die Sie benutzt haben.
- Während eine Besprechung aufgenommen wird, tut `Esc` nichts: Die Aufnahme läuft weiter, und das Aufnahmefenster sowie das Dokumentenfenster darunter bleiben offen. Pausieren oder beenden Sie mit den Schaltflächen des Aufnahmefensters.
- In **Überall suchen** (`Ctrl+K`) öffnet `Enter` auf einem Ergebnis, das Sie mit `Tab` erreicht haben, dieses Ergebnis.
- Nachdem Sie einen Chat oder Brief umbenannt, verschoben, als erledigt markiert oder weggeworfen haben, geht der Fokus zu dieser Zeile oder zur nächsten, sodass Sie dort weitermachen können.
- Wenn eine Web-Aufgabe Ihnen eine Frage stellt, erhält die Frage den Fokus (nicht eine ihrer Schaltflächen, damit ein `Enter`, das für das Nachrichtenfeld gedacht war, nicht versehentlich antwortet). Nach Ihrer Antwort geht der Fokus zum Nachrichtenfeld weiter. `Esc` bricht das Bearbeiten einer gesendeten Nachricht ab.
- In einem schmalen Fenster öffnet sich das Seitenmenü über die Menüschaltfläche; wenn Sie eine Seite oder einen Chat wählen, geht der Fokus zu dieser Schaltfläche zurück.
- Um per Tastatur zu sprechen, drücken Sie `Ctrl+Shift+Space`, um **Sprechen** zu öffnen (siehe [Sprechen](help:talk#start)); halten Sie die Leertaste auf **Zum Sprechen gedrückt halten** gedrückt, drücken Sie darauf einmal `Enter` zum Starten und noch einmal zum Senden, oder schalten Sie **Zum Starten und Beenden tippen** ein. `Esc` stoppt, ein zweites `Esc` schließt das Feld. Mit **Vor dem Senden immer bestätigen** liegt der Fokus auf **Senden**: `Enter` sendet, `Esc` bricht ab.

## Mit einem Screenreader {#screen-reader}

- Eine neue Antwort wird einmal vorgelesen, wenn sie fertig ist, nicht Wort für Wort, während sie geschrieben wird. Ein langsamer Start (das Modell wird geladen, ältere Nachrichten werden zusammengefasst) wird einmal angesagt.
- Eine Antwort trägt ihre eigene Sprache und Schreibrichtung: Eine persische Antwort in einem deutschen Fenster wird auf Persisch vorgelesen. Die Namen in den Sprachlisten werden in ihrer eigenen Sprache gelesen.
- Während Sie Ihre Stimme aufnehmen, wird dem Screenreader einmal gesagt, dass StarkLLM zuhört; die Uhr, die die Sekunden zählt, wird nur angezeigt, nicht vorgelesen.
- Die Schaltflächen in den Listen der Chats, Briefe und Fristen werden mit dem Titel ihrer Zeile beschrieben, sodass Sie hören, zu welcher Zeile eine Schaltfläche gehört.
- Jedes Feld hat eine Beschriftung, auch das Passwortfeld, wenn Sie ein E-Mail-Konto hinzufügen. Bei **Lucy fragen** bleibt das Antwortfeld still, während die Antwort geschrieben wird, und die fertige Antwort wird einmal vorgelesen.

## Farben, Kontrast und Größe {#contrast}

- Textfelder, Listen und Suchfelder haben in jedem Farbschema einen Rand, der sich von der Seite abhebt, und bernsteinfarbene Warnwörter sind auf jeder Fläche dunkel genug zum Lesen.
- In einem schmalen Fenster passen sich die Bereiche der Breite an. Eine breite Tabelle in einer Antwort scrollt in ihrem eigenen Kasten, nicht die Seite.
- Schriftgröße und Farbschema sind unter [Farbschemas und Schriftgröße](help:appearance#themes) erklärt. Eine Zeile auf Persisch oder Arabisch behält ihre Reihenfolge, auch mit Datumsangaben.
- Im hohen Kontrast von Windows behalten Schalter ihre eigenen Farben, sodass der Knopf und der Zustand „an“ sichtbar bleiben.
