---
title: Sprechen
summary: Fragen Sie mit Ihrer Stimme und hören Sie die Antwort, mit jedem Betrag, Datum und jeder Kontonummer so, wie sie geschrieben sind.
keywords: sprechen, Stimme, Mikrofon, hören, zuhören, vorlesen, Gespräch, Kopfhörer, freihändig, Rest vorlesen
---

Im Sprechmodus fragen Sie mit Ihrer Stimme, und StarkLLM liest Ihnen die Antwort vor. Es ist dieselbe Antwort, die Sie beim Tippen bekämen, und sie wird im Chat gespeichert wie eine getippte Frage.

## Mit dem Sprechen beginnen {#start}

1. Öffnen Sie einen Chat und drücken Sie **Sprechen** im Eingabefeld, oder drücken Sie überall im Fenster `Strg+Umschalt+Leertaste` (auf dem Mac `Cmd+Umschalt+Leertaste`).
2. Halten Sie **Zum Sprechen gedrückt halten** (oder die Leertaste) gedrückt und sprechen Sie Ihre Frage. Auf der Schaltfläche steht dann **Loslassen zum Senden**.
3. Lassen Sie los. Ihre Worte werden auf diesem Computer aufgeschrieben und einen Moment lang angezeigt, bevor sie gesendet werden. Drücken Sie **Abbrechen** oder `Esc`, wenn sie nicht stimmen.
4. StarkLLM antwortet im Chat und liest Ihnen die Antwort vor.

Für die nächste Frage halten Sie die Schaltfläche wieder gedrückt. Wenn Sie sie gedrückt halten, während die Antwort vorgelesen wird, hört die Stimme auf: Auf der Schaltfläche steht dann **Unterbrechen und sprechen**. `Esc` stoppt, was gerade geschieht. Wenn gerade nichts geschieht, beendet `Esc` den Sprechmodus, ebenso **Schließen**.

## Einstellungen im Bereich {#options}

- **Zum Starten und Beenden tippen**: einmal drücken zum Beginnen und noch einmal zum Senden, statt die Schaltfläche zu halten.
- **Senden, wenn ich aufhöre zu sprechen**: nur mit **Zum Starten und Beenden tippen**. Ihre Frage wird gesendet, wenn Sie eine Pause machen.
- **Vor dem Senden immer bestätigen**: Ihre Worte warten im Bereich, bis Sie **Senden** drücken.
- **Antworten vorlesen**: ausschalten, um die Antworten nur als Text zu bekommen.
- **Durch Sprechen unterbrechen**: Wenn Sie sprechen, während die Antwort vorgelesen wird, hört die Stimme auf. Nutzen Sie dafür Kopfhörer. Ohne sie kann das Mikrofon die Stimme selbst hören und die Antwort anhalten.
- **Worte beim Sprechen anzeigen**: Ihre Worte erscheinen im Bereich, während Sie noch sprechen.

## So wird die Antwort vorgelesen {#reading}

StarkLLM liest dieselbe Antwort vor, die im Chat steht. Sie wird nicht gekürzt, und das KI-Modell formuliert sie nicht neu. Die Antwort, die Sie hören, hat also dieselben Angaben wie die Antwort, die Sie sehen.

- Beträge, Daten, Aktenzeichen und Telefonnummern werden genau so vorgelesen, wie sie in der Antwort stehen.
- Eine Kontonummer (IBAN) wird in Vierergruppen vorgelesen, damit Sie sie mitschreiben können.
- Eine Tabelle wird Zeile für Zeile vorgelesen: zuerst die erste Spalte, dann jeder Wert mit dem Namen seiner Spalte.
- Listen werden als Sätze vorgelesen, die Formatierungszeichen fallen weg.
- Links und Programmcode werden nicht vorgelesen. Sie bleiben im Chat.

Eine lange Antwort wird bis zu einer guten Stelle vorgelesen. Dann fragt StarkLLM **Soll ich den Rest vorlesen?**, und im Bereich steht **Den Rest vorlesen**. Drücken Sie darauf, um den Rest der Antwort zu hören. Für eine andere Frage halten Sie stattdessen die Schaltfläche gedrückt. Die ganze Antwort steht immer im Chat.

StarkLLM nutzt seine eigene Stimme für die Sprache der Antwort, wenn sie auf diesem Computer ist, sonst die Stimme des Computers. Gibt es keine Stimme für diese Sprache, bleibt die Antwort geschrieben, und der Bereich sagt das. Stimmen fügen Sie unter **Einstellungen** > **Aussehen und Sprache** > **Sprachen** hinzu.

## Ihre Stimme und der KI-Hinweis {#privacy}

Ihre Stimme wird auf diesem Computer aufgeschrieben und nicht aufbewahrt. Das Gespräch wird gespeichert wie ein getippter Chat. Wenn Sie zu sprechen beginnen, sagt StarkLLM, dass Sie mit einer KI sprechen und nicht mit einem Menschen. Wenn Ihre Worte diesen Computer verlassen können, zum Beispiel zu einem KI-Dienst im Internet, einem Websuchdienst oder verbundenen Werkzeugen, sagt der Bereich das.

## Wenn etwas nicht klappt {#problems}

- Der Bereich sagt, dass StarkLLM das Mikrofon nicht verwenden darf: Erlauben Sie das Mikrofon für StarkLLM in den Windows-Einstellungen (Datenschutz > Mikrofon) oder in den Systemeinstellungen des Macs (Datenschutz & Sicherheit > Mikrofon).
- Es wurde kein Mikrofon gefunden: Schließen Sie ein Mikrofon an und versuchen Sie es noch einmal.
- Es war nichts zu hören: Sprechen Sie etwas näher am Mikrofon.
- Das Sprachmodell ist noch nicht auf diesem Computer: Es wird einmal geladen, wenn Sie zum ersten Mal sprechen, während StarkLLM online gehen darf.
- Eine Antwort wird noch geschrieben: Warten Sie, bis sie fertig ist, und fragen Sie dann noch einmal.
- Es kam keine Antwort: Bitte versuchen Sie es noch einmal.
