---
title: Langzeitgedächtnis
summary: Lassen Sie StarkLLM Fakten merken, die Sie auswählen, etwa Vorlieben oder Namen, und sehen, ändern, heften oder löschen Sie sie.
keywords: Gedächtnis, Langzeitgedächtnis, merken, Merken, Fakten, Vorlieben, Vorschläge, anheften, vergessen, Gedächtnis löschen, Gedächtnis exportieren
---

Das Langzeitgedächtnis enthält kurze Fakten, die StarkLLM in späteren Chats berücksichtigen soll, zum Beispiel „Mein Vermieter ist Herr Weber“ oder „Antworte in kurzen Sätzen“. Das Gedächtnis gehört zu einem Arbeitsbereich: Jeder Arbeitsbereich hat sein eigenes.

## So funktioniert das Gedächtnis {#memory}

StarkLLM behält nur, was Sie auswählen. Text aus Dokumenten, Webseiten, E-Mails oder Werkzeugen wird nie von selbst zu einem Gedächtniseintrag. Es gibt drei Wege, einen Eintrag hinzuzufügen:

- **Aus einer Nachricht.** Drücken Sie im Chat unter einer Nachricht auf **Merken**. Prüfen oder kürzen Sie den Text und drücken Sie dann auf **Im Gedächtnis speichern**. Stammt der Text aus einer Antwort, behalten Sie nur, wovon Sie wissen, dass es stimmt, denn Antworten können Dokumente oder Webseiten wiedergeben. Der Eintrag gehört zum Arbeitsbereich und zum Chat dieser Nachricht, auch wenn Sie einen anderen Chat öffnen, bevor Sie auf **Im Gedächtnis speichern** drücken. Ist das Gedächtnis in diesem Arbeitsbereich aus, sagt das Fenster: „Das Gedächtnis ist in diesem Arbeitsbereich aus: Keine Antwort nutzt diesen Fakt, bis Sie es einschalten.“ Setzen Sie das Häkchen bei **Gedächtnis in diesem Arbeitsbereich auch einschalten**, um den Fakt sofort zu nutzen. Sieht der Text nach einem Passwort, einer PIN, einem Code, einer Kartennummer oder einer Kontonummer (IBAN) aus, fragt StarkLLM zuerst „Im Gedächtnis speichern?“: **Nicht speichern** oder **Trotzdem speichern**.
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

### Was die Liste zeigt

Ein Satz oben sagt, was das Gedächtnis ist. Angeheftete Einträge stehen zuerst, dann die anderen. Unter jedem Eintrag sehen Sie, warum er da ist (zum Beispiel „Sie haben „Merken“ an einer Antwort in ... gewählt.“), wie viele Antworten ihn verwendet haben und wann zuletzt. **Chat öffnen** bringt Sie zu dem Chat, aus dem er stammt.

### Was StarkLLM über Sie weiß {#about-you}

Das Fenster des Gedächtnisses heißt **Was StarkLLM über Sie weiß**. Neben Ihren Einträgen zeigt es unter **In allen Ihren Arbeitsbereichen verwendet**, was StarkLLM in jedem Arbeitsbereich über Sie nutzt:

- **Über Sie und wie geantwortet wird**: die **Antwortsprache**, wie Sie angesprochen werden möchten (**So möchte ich angesprochen werden**) und der kurze Text über Sie.
- **Ihre Angaben für Briefe**: die Angaben, die in Ihre Briefe kommen, zum Beispiel Ihre Anschrift.

Was nicht angegeben ist, zeigt „Nicht angegeben“. Hier wird nichts geändert: Drücken Sie neben einem Block auf **In den Einstellungen ändern**, um es dort zu ändern, wo es hingehört. Ihre Dokumente und Chats werden auf dieser Seite nicht gespeichert, und Erinnerungen an Fristen lesen Ihre Briefe, nie diese Seite.

## Gedächtnis ein- oder ausschalten {#memory-switches}

Jeder Arbeitsbereich hat zwei Schalter. Sie finden sie oben im Gedächtnis und unter **Einstellungen > Anweisungen für diesen Arbeitsbereich**. Sie gelten nur für Sie, auch in einem geteilten Arbeitsbereich.

- **Gedächtnis verwenden**: Ihre gespeicherten Einträge gehen mit Ihren Fragen mit. In einem neuen Arbeitsbereich ist es **aus**, bis Sie es einschalten; ein Arbeitsbereich, den es schon gab, behält es an, wo Sie nie gewählt haben. Ihre eigene Wahl gilt immer. Ist es aus, wird ab der nächsten Frage kein Eintrag verwendet, und StarkLLM macht in diesem Arbeitsbereich keine Vorschläge und zeigt keine Karte am Chat-Ende. Die Liste bleibt, und das Gedächtnis sagt: „Das Gedächtnis ist in diesem Arbeitsbereich aus. Die Fakten unten bleiben gespeichert, aber keine Antwort nutzt sie, bis Sie es einschalten.“
- **In früheren Chats nachsehen** (ausgeschaltet, solange Sie es nicht einschalten): siehe unten. Wenn Sie nur diesen Schalter einschalten, ist **Gedächtnis verwenden** dadurch nicht an.

## In früheren Chats nachsehen {#earlier-chats}

Ist das eingeschaltet, durchsucht StarkLLM Ihre eigenen früheren Chats im selben Arbeitsbereich nach Ihrer Frage, zum Beispiel „Was haben wir letztes Mal über den Vermieter gesagt?“. Es fügt der Antwort bis zu drei kurze Abschnitte hinzu und zeigt darunter jeden Chat an, zum Beispiel „Aus dem Chat „Brief an den Vermieter“, 3. Nov. 2026“. Ein Klick öffnet diesen Chat.

- Durchsucht werden nur Ihre eigenen Chats in diesem Arbeitsbereich: keine anderen Arbeitsbereiche, nicht die Chats anderer Personen in einem geteilten Arbeitsbereich, keine Chats im Papierkorb und nicht der Chat, in dem Sie gerade sind.
- Dabei wird nichts ins Gedächtnis übernommen. Abschnitte aus älteren Chats können veraltet sein; prüfen Sie, worauf es ankommt.
- Ein Chat oder eine Nachricht, die Sie löschen, wird nicht mehr durchsucht.
- Fragen Sie nach einem früheren Chat, während das ausgeschaltet ist, bietet StarkLLM einmal an, es einzuschalten.
- Schalten Sie es aus, hört StarkLLM sofort auf und fragt, ob der Suchindex Ihrer früheren Chats gelöscht werden soll. Ihre Chats bleiben erhalten.

## Dinge zum Behalten und Angaben für alle Arbeitsbereiche {#keep-and-global}

Wenn Sie einen Chat verlassen oder eine Weile pausieren, kann eine kleine Karte am Rand melden, dass StarkLLM etwas bemerkt hat, das Sie behalten könnten. Sie stammt nur aus Ihren eigenen Nachrichten, nie aus Antworten, Dokumenten oder Webseiten, und es wird nichts gespeichert, bevor Sie klicken. Zu jedem Punkt können Sie **Behalten**, **Nicht dieses** oder **Solche Vorschläge nie machen** wählen (ähnliche Vorschläge hören dann auf; unten im Gedächtnis können Sie sie wieder erlauben). Die Karte erscheint höchstens einmal pro Chat, nie bei ausgeschaltetem **Gedächtnis verwenden** und gar nicht, wenn es nichts zu behalten gibt. Schließen Sie sie, warten die Vorschläge unter **Vorschläge**.

Passt etwas zu einem vorhandenen Eintrag, zum Beispiel eine neue Adresse, fragt die Karte „„…“ durch „…“ ersetzen?“. Wählen Sie **Ersetzen**, **Beide behalten** oder **Nein**. Ein ersetzter Eintrag wird nicht gelöscht: Er wandert mit seinen Daten nach **Früher**, wird in Antworten nicht verwendet, und Sie können ihn mit **Wiederherstellen** zurückholen oder löschen.

Mit der Weltkugel an einem Eintrag verwenden Sie ihn in **allen meinen Arbeitsbereichen**, zum Beispiel Ihren Namen, Ihre Sprache oder Ihre Adresse. Bis zu 8 solcher Angaben sind möglich. Sie zählen in dieselben Grenzen wie andere Einträge, folgen dem Schalter **Gedächtnis verwenden** jedes Arbeitsbereichs, und andere Personen Ihres Haushalts sehen sie nie.

Wurde ein Eintrag ein halbes Jahr in keiner Antwort verwendet, zeigt er **Stimmt das noch?** mit **Ja, stimmt noch**, **Ändern** und **Löschen**. Nichts wird von selbst gelöscht.

> **Hinweis:** Das Gedächtnis wird auf diesem Computer gespeichert. Ist der Schutz eingeschaltet, wird der Text Ihrer Einträge verschlüsselt gespeichert. Siehe [Konto und Schutz](help:account-protection#protection).
