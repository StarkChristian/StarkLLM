---
title: Chat
summary: Stellen Sie Fragen zu Ihren Briefen und Dokumenten, nutzen Sie die Optionen im Eingabefeld und stellen Sie Nebenfragen.
keywords: Chat, fragen, Frage, Antwort, Nachricht, senden, Sprache, Spracheingabe, Mikrofon, Bild, Quellen, exportieren, zusammenfassen, Modelle vergleichen, Websuche, Nebenfrage, merken
---

Fragen Sie StarkLLM in Ihren eigenen Worten zu Ihren Dokumenten. Jeder Chat gehört zu einem Arbeitsbereich und verwendet dessen Dokumente.

## Eine Frage stellen {#ask}

1. Klicken Sie in der Seitenleiste auf **Chat**. Ein neuer Chat zeigt Vorschläge wie **Was will dieser Brief von mir?**. Klicken Sie auf einen davon oder tippen Sie Ihre eigene Frage.
2. Tippen Sie in das Feld **Nachricht an StarkLLM oder Datei hierher ziehen…** und drücken Sie `Enter`, um zu senden. `Shift+Enter` oder `Ctrl+Enter` beginnt eine neue Zeile.
3. Wenn Sie lieber sprechen, drücken Sie auf das Mikrofon (**Sprachnachricht aufnehmen**), sprechen Sie und drücken Sie dann auf **Stoppen**. Ihre Worte werden auf diesem Computer ins Feld geschrieben.
4. Während eine Antwort geschrieben wird, beenden Sie sie mit **Antwort anhalten**.

Dauert eine Antwort auf diesem Computer zu lange, geht sie nicht verloren: Was schon geschrieben wurde, bleibt stehen, und StarkLLM sagt in Ihrer Sprache, dass der Computer zu langsam war. Stellen Sie dann eine kürzere oder einfachere Frage, oder drücken Sie auf **StarkLLM-Modellverwaltung öffnen** und wählen Sie ein schnelleres Modell.

Unter einer Antwort nennt **Dokumente** oder **Wissensdatenbank** die Dateien, die verwendet wurden. Klicken Sie darauf, um die Textstellen zu sehen und die Seite zu öffnen. Mit den Schaltflächen unter einer Nachricht können Sie **In die Zwischenablage kopieren**, **Nachricht bearbeiten**, **Antwort neu erzeugen**, **Merken**, **Vorlesen** oder **Diese Antwort als Word oder PDF speichern**.

**Vorlesen** liest die Antwort in der Sprache vor, in der sie geschrieben ist. Hat dieser Computer keine Stimme für die Sprache, sagt StarkLLM das unter der Antwort und bietet die Stimme mit ihrer Größe an, falls es eine gibt. Alle Stimmen stehen unter **Einstellungen** > **Aussehen und Sprache** > **Sprachen**; dort können Sie sie auch wieder entfernen.

Daten und Wochentage in einer Antwort werden geprüft: Nennt das KI-Modell ein falsches Fristdatum oder einen falschen Wochentag, ergänzt StarkLLM eine Zeile mit dem richtigen. Wenn Sie fragen, ob Sie einen Brief oder eine eingefügte Textnachricht bezahlen sollen, die Anzeichen eines Betrugs zeigt, beginnt die Antwort mit der Warnung, und Kontonummer und Zahlungsempfänger daraus werden nicht wiederholt. Fragen Sie zu einem Dokument mit Anzeichen eines Betrugs, zum Beispiel ob Sie auf dessen Seite Ihre Kartendaten eingeben sollen, rät die Antwort nicht, das zu tun, was das Dokument verlangt: StarkLLM setzt an die Stelle eines solchen Rats einen Hinweis zur Vorsicht.

Liegt ein Vertrag bei Ihren Dokumenten? Dann können Sie fragen: „Bis wann kann ich kündigen?“ Verlangt der Vertrag die Kündigung eine bestimmte Zeit vor seinem Ende, rechnet StarkLLM vom Enddatum im Vertrag zurück, nicht von heute an. Nennt der Vertrag kein eindeutiges Enddatum, rechnet StarkLLM keinen Tag aus: Bitte sehen Sie dann selbst im Vertrag nach.

Schreibt eine Antwort einen Tag im persischen und im gregorianischen Kalender, ist es derselbe Tag. Stammt der gregorianische Tag aus Ihren Dokumenten, aus Ihrer Nachricht oder aus einem Datum, das StarkLLM für diese Frage berechnet hat, steht daneben der persische Tag, der dazugehört; das gregorianische Datum bleibt, wie es ist. Stammt der persische Tag aus Ihren Nachrichten oder Dokumenten und der gregorianische daneben ist ein anderer Tag, lässt StarkLLM das gregorianische Datum weg.

StarkLLM rechnet Daten selbst aus und überlässt das nicht dem KI-Modell: die Tage zwischen zwei Daten, die Tage bis zu einem Datum, eine Frist wie „innerhalb von 14 Tagen nach Erhalt“, Arbeitstage und Daten im persischen Kalender. Feiertage kennt es nicht, sie zählen deshalb als Arbeitstage. Bitte prüfen Sie ein wichtiges Datum am Brief.

Über dem Gespräch finden Sie **Nebenfragen**, **Chat zusammenfassen** und **Chat exportieren**. Zeigen Sie mit der Maus auf eine dieser Schaltflächen oder springen Sie mit `Tab` dorthin, um zu lesen, was sie tut. Um einen Chat umzubenennen, anzuheften, zu verschieben oder zu löschen, zeigen Sie in der Seitenleiste mit der Maus darauf.

Auch die Schaltflächen des Eingabefelds erklären sich selbst: Zeigen Sie mit der Maus auf eine, springen Sie mit `Tab` dorthin oder drücken Sie auf einem Touchscreen lange darauf, und ein kurzer Text sagt, was sie tut.

Unter dem Nachrichtenfeld erinnert eine Zeile immer daran, dass die Antworten von einer KI kommen und Fehler enthalten können.

Ab drei Fragen stehen am Rand des Gesprächs kleine Punkte, einer für jede Frage. Zeigen Sie auf einen Punkt, um die Frage und den Anfang der Antwort zu sehen, und klicken Sie darauf, um dorthin zu gehen. Die Schaltfläche über den Punkten, **Fragen in diesem Chat**, öffnet eine Liste aller Fragen mit einer Suche. In einem schmalen Fenster wird nur diese Schaltfläche angezeigt.

## Diktieren {#dictation}

Beim ersten Mal lädt StarkLLM einmalig eine Spracherkennung (etwa 150 MB) und zeigt, wie weit sie ist. Danach bleiben Ihre Worte auf diesem Computer, und es ist kein Internet nötig. Die Spracherkennung startet, während Sie noch sprechen.

- Vor dem ersten Diktat fragt StarkLLM einmal, welche Sprachen Sie sprechen. Die Sprachen der App, dieses Computers mit seinen Tastaturen und Ihrer letzten Chats sind schon angekreuzt; ein Klick genügt. Ändern können Sie das unter **Einstellungen** > **Aussehen und Sprache** > **Sprachen** bei **Sprachen, die ich spreche**. Bei mehreren Sprachen bieten Schaltflächen nach jedem Diktat dieselbe Aufnahme in den anderen an.
- Die Namen Ihres geöffneten Arbeitsbereichs und seiner Dokumente helfen, Namen richtig zu schreiben. Sie bleiben auf diesem Computer.
- Auf einem schnellen Computer kann StarkLLM eine größere Spracherkennung anbieten, die weniger Fehler macht. Sie wird nur geladen, wenn Sie zustimmen; die Größe wird genannt. In denselben Einstellungen können Sie auch selbst wählen.
- Persisch, Arabisch und Hindi: In diesen Sprachen macht die Standard-Spracherkennung viele Fehler. StarkLLM sagt das vor dem ersten Diktat und bietet eine bessere an. Auf einem starken Computer ist das die große: Sie macht am wenigsten Fehler, das Aufschreiben dauert aber länger. Mit der mittleren hat Persisch noch viele Fehler.

## Etwas in einem Chat finden {#find}

Drücken Sie `Ctrl+F` und schreiben Sie ein Wort in **In diesem Chat suchen**. Durchsucht werden Ihre Fragen und die Antworten; die Pfeile führen zu **Nächster Treffer** und **Vorheriger Treffer**, `Esc` schließt die Suche.

Wenn Sie nach oben geblättert haben, bringt Sie **Zum Neuesten** zurück ans Ende.

Auf eine lange Antwort müssen Sie nicht warten: In der Desktop-App sagt Ihnen eine kurze Meldung Ihres Computers Bescheid, wenn eine Antwort, die länger als 10 Sekunden gedauert hat, fertig ist und StarkLLM nicht im Vordergrund steht. Sie zeigt weder Ihre Frage noch die Antwort. Abschalten können Sie sie mit **Melden, wenn eine Antwort fertig ist** in **Einstellungen** > **Antworten und KI-Modell**.

## Optionen für Ihre Frage {#options}

Die Schaltfläche **+** im Eingabefeld bietet **Datei hinzufügen**, **Bild hinzufügen** und **Vorlage hinzufügen**. Sie können auch Dateien ins Fenster ziehen oder einen Screenshot ins Feld einfügen. Ein Bild geht an ein Bildmodell auf diesem Computer.

Zwei kleine Schalter im Eingabefeld legen fest, woher die Antwort kommt:

- **Wissensdatenbank**: durchsucht zusätzlich die Ordner Ihrer Wissensdatenbank. Ist sie eingeschaltet, zeigt ein kleines Zahnrad daneben, welche Ordner durchsucht werden, und lässt Sie diese auswählen. Siehe [Arbeitsbereiche](help:workspaces#folders).
- **Websuche**: Ihre Frage wird an DuckDuckGo gesendet (oder, falls dort keine Antwort kommt, an Startpage, Mojeek oder Wikipedia). Websuche und Web-Aufgaben sind aus, solange der Datenschutz-Schalter auf **Offline** oder **Vertraulich** steht. Siehe [Datenschutz-Schalter](help:privacy#levels). Erfahrene Nutzer können [einen eigenen Schlüssel eines Suchdienstes](help:models#web-search-key) verwenden.

Unter **Modi** bietet das Menü **+** außerdem Arbeitsweisen an. Ein eingeschalteter Modus erscheint als farbiges Kärtchen im Eingabefeld; sein **x** schaltet ihn aus:

- **Web-Aufgabe** und **Terminal**: In der Desktop-App unter Windows arbeitet StarkLLM auf Websites in seinem eigenen Browser oder in einem Projektordner, den Sie wählen. Es fragt Sie, bevor es etwas bucht oder sendet, und vor jedem Befehl und jeder Dateiänderung. Bezahlen, Kaufen, Überweisungen und Anmelden sind immer Ihre eigenen Schritte. Das **Terminal** steht erst im Menü, wenn Sie **Das Terminal im +-Menü zeigen** unter **Einstellungen** > **Datenschutz und Erlaubnisse** einschalten. Siehe [Web-Aufgaben](help:web-tasks#start).
- **Modelle vergleichen**: Stellt dieselbe Frage einem zweiten Modell auf diesem Computer. Danach wählen Sie **Erste Antwort behalten** oder **Zweite Antwort behalten**.

Ist in den Einstellungen ein Cloud-Anbieter gewählt, zeigt ein Hinweis, welcher Dienst Ihre Frage erhält.

## Eine Webseite öffnen oder lesen {#open-page}

Schreiben Sie zum Beispiel „Öffne starkllm.com“ oder „Was steht auf starkllm.com?“, auch per Sprache („stark l l m Punkt com“).

1. Der Chat zeigt die Adresse und die Schaltfläche **starkllm.com öffnen**. Bei einer Frage zum Inhalt gibt es auch **starkllm.com lesen und antworten**.
2. Vor Ihrem Klick wird nichts geöffnet, gelesen oder gesendet. Unter Windows öffnet sich die Seite im eigenen Browserfenster von StarkLLM, auf dem Mac in Ihrem gewohnten Browser.
3. Ist die Seite im eigenen Fenster von StarkLLM geöffnet, beantwortet **Diese Seite für die Antwort nutzen** Ihre Frage aus dem, was das Fenster zeigt.

Bringt eine Websuche nichts, öffnet **Im Browser suchen** die Suche mit Ihrer Frage. Fragt der Suchdienst, ob Sie ein Mensch sind, beantworten Sie das dort.

Eine Adresse aus einem Brief, der nach Betrug aussieht, bietet StarkLLM nicht an. Im Modus **Offline** und **Vertraulich** wird keine Seite geöffnet.

## Nebenfragen {#side-question}

Mit einer Nebenfrage fragen Sie zu einer einzelnen Textstelle, ohne den Chat zu verändern.

1. Markieren Sie Text in einer Antwort oder in einem geöffneten Dokument.
2. Drücken Sie auf **Dazu fragen**; die Schaltfläche erscheint unter der Markierung. Sie können auch die Schaltfläche **Nebenfragen** über dem Chat drücken.
3. Tippen Sie eine kurze Frage und drücken Sie `Enter`.

Die Antwort entsteht auf diesem Computer aus dem markierten Text und dem Chat auf dem Bildschirm; Ihre Dokumente werden nicht erneut durchsucht. Nebenfragen werden mit dem Chat gespeichert, und StarkLLM erfährt mit Ihrer nächsten Nachricht davon. Drücken Sie `Esc`, um den Bereich zu schließen.

## Temporärer Chat {#temporary}

Für eine Frage, die nichts behalten soll, zum Beispiel zu Schulden oder zur Gesundheit, gibt es den temporären Chat.

1. Öffnen Sie einen neuen Chat, der noch leer ist. Auch die leere Startseite eines Arbeitsbereichs geht: Sie legt einen neuen temporären Chat an.
2. Schalten Sie **Temporärer Chat** ein. Der Hinweis dazu lautet: „Einschalten für einen Chat, der nicht gespeichert wird und beim Schließen verschwindet.“
3. Stellen Sie Ihre Fragen. Ein Hinweis über dem Chat sagt: „Temporärer Chat: nicht gespeichert, nicht gemerkt. Er verschwindet beim Schließen.“

Wählen Sie ihn vor der ersten Frage: Sobald Sie gefragt haben, bleibt der Chat, was er ist. Ein temporärer Chat steht nicht in der Chatliste, nicht in der Suche, nicht auf der Übersicht und nicht bei **In früheren Chats nachsehen**. Er liest und schreibt das Gedächtnis nicht, und **Merken** wird nicht angeboten.

Wenn Sie ihn schließen (anderen Chat öffnen, **+** drücken, den Arbeitsbereich wechseln oder das Fenster schließen oder neu laden), werden der Chat, seine Nachrichten und seine Nebenfragen endgültig entfernt, ebenso der Text, den Sie getippt, aber nicht gesendet hatten. Er kommt nicht in den **Papierkorb**. Wurde das Fenster hart geschlossen, wird der Chat beim nächsten Start von StarkLLM entfernt.

Solange der Chat offen ist, liegen seine Nachrichten nur deshalb auf diesem Computer, damit StarkLLM antworten kann; Sicherungen enthalten nie einen temporären Chat. Eine Webaufgabe, die Sie aus einem temporären Chat starten, hinterlässt keine Seite im Verlauf des Browserfensters, und mit dem Schließen des Chats endet die Aufgabe.

## In einem Chat zurückgehen {#rewind}

Unter jeder Frage und jeder ganzen Antwort gibt es ein Menü, „Zurückgehen oder von hier einen neuen Chat beginnen“, mit zwei Möglichkeiten.

- **Bis hierhin zurückspulen**: Die späteren Nachrichten verlassen den Chat. Bei einer Frage geht auch die Frage, und ihr Text kommt zurück ins Eingabefeld, damit Sie ihn ändern können. Nichts geht verloren: Die entfernten Nachrichten wandern als eigener Chat in den **Papierkorb**.
- **Neuer Chat ab hier**: ein neuer Chat im selben Arbeitsbereich und Ordner, mit Kopien der Nachrichten bis hier samt ihren Quellen sowie der Nebenfragen und angehefteten Nachrichten darunter. Sein Titel ist „… (Kopie)“. Der alte Chat bleibt, wie er ist.

Nach dem Zurückspulen zeigt der Chat den Hinweis „Hier wurden Nachrichten entfernt. Sie liegen im Papierkorb.“ mit der Schaltfläche **Zurückholen**. Haben Sie schon etwas Neues gefragt, steht dort „Der Chat ist inzwischen weitergegangen. Die entfernten Nachrichten liegen im Papierkorb.“ Dann können Sie sie im **Papierkorb** als eigenen Chat wiederherstellen oder endgültig löschen.

Was zu den entfernten Nachrichten gehörte (Nebenfragen, angeheftete Nachrichten, Vorschläge fürs Gedächtnis), geht mit ihnen und kommt mit ihnen zurück. **In früheren Chats nachsehen** findet den entfernten Teil nie.

## Passwörter und Kartennummern {#secrets}

Bevor eine Nachricht gesendet wird, sieht sich StarkLLM an, was Sie getippt haben. Sieht es nach einem Passwort, einer PIN, einem Code oder einer Kartennummer aus, zeigt ein Fenster „Das sieht nach einem Passwort, einer PIN oder einem Code aus“. StarkLLM braucht es im Chat nicht: Was Sie hier senden, geht an das KI-Modell und wird mit dem Chat gespeichert. Fragt eine Website danach, tippen Sie es nur im Fenster der Website ein. Drücken Sie auf **Nachricht ändern**, um zum Eingabefeld zurückzukehren, oder auf **Trotzdem senden**, um es zu senden.

Eine Kontonummer (IBAN) hält eine Nachricht nicht auf, weil viele nach der Nummer auf einer Rechnung fragen, aber StarkLLM behält sie nie im Gedächtnis. Die Prüfung kann nicht jedes Geheimnis finden; sehen Sie sich Ihre Nachricht deshalb an, bevor Sie sie senden.

Unter dem Nachrichtenfeld steht eine Zeile: „Sie sprechen mit einer KI, nicht mit einem Menschen. Antworten können Fehler enthalten.“

> **Hinweis:** Antworten werden von einer KI erzeugt und können Fehler enthalten. Prüfen Sie wichtige Angaben im Originaldokument.
