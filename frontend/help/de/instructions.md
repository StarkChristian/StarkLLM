---
title: Anweisungen und Vorlagen
summary: Erzählen Sie StarkLLM etwas über sich und wie es antworten soll, geben Sie einem Arbeitsbereich eine eigene Rolle und verwenden Sie Texte mit Vorlagen wieder.
keywords: eigene Anweisungen, Anweisungen, Profil, Persona, Rolle, Systemanweisung, Systemprompt, Anweisungen für den Arbeitsbereich, Ton, Stil, Vorlage, Vorlagen, Prompt-Vorlage, Platzhalter, Variablen, Text wiederverwenden
---

Mit Anweisungen ändern Sie, wie StarkLLM antwortet, ohne sich in jeder Nachricht zu wiederholen. Eigene Anweisungen gelten überall; Anweisungen für einen Arbeitsbereich gelten nur dort.

## Eigene Anweisungen {#instructions}

Öffnen Sie **Einstellungen** > **Antworten und KI-Modell** > **Über Sie und wie geantwortet wird**. Es gibt zwei Felder:

- **Über Sie**: was StarkLLM über Sie wissen soll, zum Beispiel Ihren Beruf oder den Ort, in dem Sie wohnen.
- **Wie StarkLLM antworten soll**: zum Beispiel „Antworte immer knapp“, „Verwende Aufzählungspunkte“ oder „Verwende einen förmlichen Ton“.

Wählen Sie **Anweisungen speichern**. Sie gelten für die Antworten Ihres Kontos in jedem Arbeitsbereich.

## Anweisungen für einen Arbeitsbereich {#workspace}

Ein Arbeitsbereich kann eine eigene Rolle haben, zum Beispiel Programmierhilfe, juristische Analyse oder Sprachlehrer.

1. Wechseln Sie zu dem Arbeitsbereich, den Sie ändern möchten. Die Seite bezieht sich immer auf den aktiven Arbeitsbereich und zeigt seinen Namen.
2. Öffnen Sie **Einstellungen** > **Antworten und KI-Modell** > **Anweisungen für diesen Arbeitsbereich**.
3. Schreiben Sie die Anweisungen in **Systemanweisung des Arbeitsbereichs**.
4. Wählen Sie **Anweisungen speichern**.

Die Anweisungen gelten für alle neuen Nachrichten in diesem Arbeitsbereich. Ihre eigenen Anweisungen gelten weiterhin zusätzlich. Um zum normalen Verhalten von StarkLLM zurückzukehren, leeren Sie das Feld und wählen Sie erneut **Anweisungen speichern**.

Ist kein Arbeitsbereich aktiv, bittet die Seite Sie, zuerst zu einem zu wechseln.

## Meine Wörter {#glossary}

Ihre eigenen Übersetzungen von Wörtern in Ihren Briefen, zum Beispiel „Nebenkosten“ = „service charges“. StarkLLM nutzt sie, wenn so ein Wort in Ihrer Frage oder im Dokument steht, auch beim Übersetzen.

**Einstellungen** > **Antworten und KI-Modell** > **Meine Wörter**: **Wort im Brief**, **Ihre Übersetzung**, **Hinzufügen**. **Aus Datei laden** / **Als Datei speichern**.

Sie können es auch im Chat sagen: „Übersetze Nebenkosten immer mit service charges“. StarkLLM fragt dann, bevor es speichert.

Nur auf diesem PC gespeichert und verschlüsselt, wenn der Schutz eingeschaltet ist (Einstellungen, Schutz).

## Vorlagen {#templates}

Eine Vorlage ist ein Text, den Sie oft verwenden und gespeichert haben, damit Sie ihn mit zwei Klicks einfügen können.

1. Wählen Sie im Chat die Schaltfläche **+** neben dem Eingabefeld und dann **Vorlage hinzufügen**.
2. Wählen Sie in **Vorlagen** die Option **Erstellen**.
3. Geben Sie einen **Titel**, den **Text der Vorlage** und, wenn Sie möchten, **Schlagwörter (optional)** durch Kommas getrennt ein.
4. Wählen Sie **Vorlage speichern**.

Um eine Vorlage zu verwenden, klicken Sie in der Liste darauf. Ihr Text wird in das Eingabefeld eingefügt, hinter alles, was Sie schon getippt haben. Sie können ihn vor dem Senden noch ändern.

Vorlagen können Lücken in doppelten geschweiften Klammern enthalten, zum Beispiel `{{customer}}` oder `{{date}}`. Wenn Sie eine solche Vorlage wählen, bittet StarkLLM Sie, jede Lücke auszufüllen (**Platzhalter ausfüllen**); wählen Sie **Einfügen**, um den fertigen Text hinzuzufügen.

Mit **Vorlagen durchsuchen…** finden Sie eine Vorlage über ihren Titel oder ihre Schlagwörter. **Bearbeiten** ändert eine Vorlage; **Löschen** entfernt sie, nachdem Sie bestätigt haben.
