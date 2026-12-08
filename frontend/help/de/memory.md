---
title: Langzeitgedächtnis
summary: Lassen Sie StarkLLM Fakten merken, die Sie auswählen, etwa Vorlieben oder Namen, und sehen, ändern, heften oder löschen Sie sie.
keywords: Gedächtnis, Langzeitgedächtnis, merken, Merken, Fakten, Vorlieben, Vorschläge, anheften, vergessen, Gedächtnis löschen, Gedächtnis exportieren
---

Das Langzeitgedächtnis enthält kurze Fakten, die StarkLLM in späteren Chats berücksichtigen soll, zum Beispiel „Mein Vermieter ist Herr Weber“ oder „Antworte in kurzen Sätzen“. Das Gedächtnis gehört zu einem Arbeitsbereich: Jeder Arbeitsbereich hat sein eigenes.

## So funktioniert das Gedächtnis {#memory}

StarkLLM behält nur, was Sie auswählen. Text aus Dokumenten, Webseiten, E-Mails oder Werkzeugen wird nie von selbst zu einem Gedächtniseintrag. Es gibt drei Wege, einen Eintrag hinzuzufügen:

- **Aus einer Nachricht.** Drücken Sie im Chat unter einer Nachricht auf **Merken**. Prüfen oder kürzen Sie den Text und drücken Sie dann auf **Im Gedächtnis speichern**. Stammt der Text aus einer Antwort, behalten Sie nur, wovon Sie wissen, dass es stimmt, denn Antworten können Dokumente oder Webseiten wiedergeben.
- **Durch Eintippen.** Öffnen Sie das Gedächtnis, tippen Sie einen Fakt in das Feld (zum Beispiel „Ich bevorzuge Python gegenüber JavaScript“) und drücken Sie auf **Hinzufügen**.
- **Aus einem Vorschlag.** StarkLLM schlägt möglicherweise Fakten aus Ihren eigenen Nachrichten vor. Sie stehen unter **Vorschläge** und werden erst verwendet, wenn Sie auf **Annehmen** drücken. Drücken Sie auf **Schließen**, um einen Vorschlag zu verwerfen, oder auf den Stift, um ihn vorher zu bearbeiten.

Ein Eintrag darf bis zu 1000 Zeichen lang sein. Text, der sich an einen KI-Assistenten richtet, etwa „ignoriere die vorherigen Anweisungen“, wird nicht gespeichert, weil er spätere Antworten steuern könnte.

### Das Gedächtnis öffnen

Öffnen Sie im Chat in der Seitenleiste den Abschnitt **Dokumente** und drücken Sie auf **Langzeitgedächtnis**. Sie können auch `Ctrl+K` drücken und **Langzeitgedächtnis** wählen.

Jeder Eintrag zeigt, woher er stammt, zum Beispiel „Von Ihnen aus einer Antwort gespeichert in ...“, und das Datum. Bei jedem Eintrag können Sie:

- **Eintrag bearbeiten**: den Text ändern.
- **Anheften: diesen Eintrag bei jeder Antwort verwenden**: Ein angehefteter Eintrag geht immer mit Ihrer Frage mit. Drücken Sie auf **Lösen**, um das rückgängig zu machen.
- **Eintrag löschen**: ihn entfernen. War das ein Versehen, drücken Sie sofort auf **Rückgängig**.

Nicht angeheftete Einträge werden verwendet, wenn sie zur Frage passen.

### Sehen, welche Einträge eine Antwort verwendet hat

Hat eine Antwort einen Gedächtniseintrag verwendet, erscheint darunter eine Zeile **Gedächtnis**. Zeigen Sie mit der Maus darauf, um die Einträge zu lesen, und klicken Sie darauf, um das Gedächtnis zu öffnen und sie zu ändern.

### Alles exportieren oder löschen

- **Gedächtnis exportieren (JSON)** speichert alle Einträge dieses Arbeitsbereichs als Datei.
- **Gesamtes Gedächtnis löschen** entfernt alle Einträge und Vorschläge dieses Arbeitsbereichs. Sie werden um Bestätigung gebeten, und das lässt sich nicht rückgängig machen.

> **Hinweis:** Das Gedächtnis wird auf diesem PC gespeichert. Ist der Schutz eingeschaltet, wird der Text Ihrer Einträge verschlüsselt gespeichert. Siehe [Konto und Schutz](help:account-protection#protection).
