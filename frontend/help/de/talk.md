---
title: Sprechen
summary: Sprechen Sie mit StarkLLM und hören Sie die Antwort. Die Stimme ist eine Computerstimme und läuft auf Ihrem Computer.
keywords: sprechen, Stimme, Mikrofon, vorlesen, Antwort vorlesen, Computerstimme, unterbrechen, tippen, Leertaste, Senden, wenn ich aufhöre zu sprechen, freihändig
---

Mit **Sprechen** reden Sie mit StarkLLM und hören die Antwort. Sie sagen, was Sie möchten, StarkLLM schreibt es auf, antwortet im Chat und liest die Antwort vor, während sie geschrieben wird. Das Gespräch wird gespeichert wie ein getippter Chat.

## Ein Gespräch führen {#start}

1. Öffnen Sie einen Chat und klicken Sie auf **Sprechen** (das Symbol mit den Schallwellen unter dem Eingabefeld). Das Sprechen-Feld öffnet sich über dem Eingabefeld.
2. Halten Sie **Zum Sprechen gedrückt halten** gedrückt, oder die Leertaste, solange die Taste ausgewählt ist, und sprechen Sie. Das Feld sagt, dass StarkLLM zuhört. Lassen Sie los, wenn Sie fertig sind; ein viel zu kurzer Druck wird ignoriert.
3. StarkLLM schreibt auf, was Sie gesagt haben, sendet es und antwortet. Die Antwort steht im Chat und wird vorgelesen.

Ein Beitrag kann bis zu zwei Minuten lang sein. Mit **Worte beim Sprechen anzeigen** sehen Sie Ihre Worte schon beim Sprechen; wenn Sie aufhören, wird die ganze Aufnahme noch einmal aufgeschrieben, und dieser Text wird gesendet.

Beim Sprechen sind die Antworten kurz und einfach: ein paar Sätze, ohne Tabellen oder Listen, weil eine Stimme sie nicht vorlesen kann. Wenn Sie einen Brief oder eine E-Mail zum Aufbewahren möchten, schreibt StarkLLM ihn vollständig, wie in einem getippten Chat.

## Festlegen, wie es funktioniert {#options}

Das Feld hat unter der Taste diese Optionen:

- **Zum Starten und Beenden tippen**: einmal tippen zum Starten und einmal zum Senden, statt zu halten. Das hilft, wenn Sie keine Taste halten können.
- **Senden, wenn ich aufhöre zu sprechen**: standardmäßig aus und nur zusammen mit **Zum Starten und Beenden tippen** möglich. Ist sie an, sendet StarkLLM Ihre Nachricht, sobald es hört, dass Sie fertig sind; ein zweites Tippen ist nicht nötig. Lassen Sie sie aus, wenn Sie beim Nachdenken gern Pausen machen: Dann bestimmen Sie, wann gesendet wird. Wenn Sie die Taste halten, endet Ihr Beitrag immer mit dem Loslassen.
- **Antworten vorlesen**: standardmäßig an. Schalten Sie sie aus, um die Antworten nur als Text zu bekommen.
- **Durch Sprechen unterbrechen**: Sie können die Stimme durch Sprechen stoppen. Benutzen Sie Kopfhörer: Ohne sie kann die Stimme sich selbst unterbrechen. Standardmäßig ist sie nur dort an, wo der Computer verhindern kann, dass die Stimme sich selbst hört.
- **Worte beim Sprechen anzeigen**: dieselbe Einstellung wie beim [Diktieren](help:chat#dictation).

## Sie wissen immer, dass es ein Computer ist {#computer-voice}

Die Stimme von StarkLLM ist eine Computerstimme, und Sprechen sagt das auch:

- Wenn ein Gespräch beginnt, sagt die Stimme: „Hallo, hier spricht StarkLLM. Ich bin eine Computerstimme, kein Mensch. Ich arbeite auf Ihrem Computer.“
- Das Feld schreibt während des ganzen Gesprächs: „Sie sprechen mit einem Computerprogramm (KI). Ihre Stimme bleibt auf diesem Computer.“ Haben Sie in den Einstellungen einen KI-Dienst im Internet gewählt, sagt die Stimme beim Start, dass die Antworten von diesem Dienst kommen, und das Feld sagt außerdem, dass Ihre Worte dorthin gehen und die Antwort von dort kommt.
- **Computerstimme** wird angezeigt, sobald die Stimme von StarkLLM spricht.
- Nach einer Pause von etwa zehn Minuten oder nachdem das Fenster im Hintergrund war, sagt und schreibt StarkLLM „Hier spricht weiterhin StarkLLM, ein Computerprogramm.“, bevor es wieder spricht.
- Wenn Sie fragen, ob Sie mit einem Menschen sprechen, soll StarkLLM wahrheitsgemäß antworten: Es ist ein Computerprogramm.

Diese Hinweise lassen sich nicht ausschalten.

## Beenden {#stop}

- Drücken Sie `Esc`, um zu beenden, was gerade läuft: Zuhören, Nachdenken oder Sprechen. Drücken Sie `Esc` noch einmal oder klicken Sie auf das **x**, um das Feld zu schließen.
- Solange die Stimme spricht, stoppen Sie sie mit der Taste (**Unterbrechen und sprechen**) und sprechen sofort selbst. Mit **Durch Sprechen unterbrechen** genügt es auch, einfach zu sprechen.
- Im Tippmodus beendet **Beenden und senden** Ihren Beitrag.
- Auch der Wechsel zu einem anderen Chat beendet das Sprechen.

## Was auf Ihrem Computer bleibt {#privacy}

- Ihre Stimme wird auf diesem Computer aufgeschrieben und nicht aufbewahrt. Das Sprachmodell und die Stimme laufen auf diesem Computer.
- Die Worte, die Sie gesagt haben, stehen als Text im Chat, wie eine getippte Nachricht. Sie gehen dorthin, wohin eine getippte Nachricht ginge: zum gewählten Modell und, wenn Sie in den Einstellungen einen Cloud-Anbieter gewählt haben, zu diesem Dienst. Ein Hinweis sagt, zu welchem. Ist die **Websuche** an, geht die Frage an den Suchdienst.
- Wenn das Sprachmodell in Ihrer Sprache viele Fehler macht, sagt das Feld es; beim [Diktieren](help:chat#dictation) steht, wie Sie ein besseres bekommen. Gibt es für Ihre Sprache noch keine Stimme, wird die Antwort nur geschrieben.
