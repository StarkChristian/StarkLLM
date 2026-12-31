---
title: KI-Modelle
summary: Wählen, laden und entfernen Sie KI-Modelle in der Modellverwaltung, sehen Sie, welche zu diesem Computer passen, und stellen Sie ein, wie Antworten erzeugt werden.
keywords: Modell, Modelle, KI-Modell, Modellverwaltung, Model Hub, Modell herunterladen, installieren, Modell löschen, Modell wechseln, Ollama, Cloud, API-Schlüssel, Temperatur, Grafikkarte, GPU, Arbeitsspeicher, empfohlen
---

StarkLLM antwortet mit einem KI-Modell, das auf diesem Computer läuft. Beim ersten Start wählt die Desktop-App ein Modell, das zu Ihrer Hardware passt, und die Übersicht erklärt diese Wahl einmal. Sie können das Modell jederzeit wechseln.

## Die Modellverwaltung {#hub}

Öffnen Sie die Modellverwaltung mit der Schaltfläche **KI-Modell** unten in der Seitenleiste (sie zeigt das verwendete Modell), oder drücken Sie `Ctrl+K` und wählen Sie **Modelle verwalten und wechseln**.

Oben zeigt die Modellverwaltung **Dieser Computer** (Arbeitsspeicher, Grafikkarte, freier Speicherplatz) und welches Modell StarkLLM dafür empfiehlt und warum. Sie nennt möglicherweise auch ein Modell **Für Fragen zu Bildern**.

Auf einem Computer mit wenig Arbeitsspeicher hängt das empfohlene Modell auch von Ihrer Sprache ab, weil manche kleinen Modelle manche Sprachen besser schreiben als andere.

Die Modellverwaltung hat zwei Reiter:

- **Empfohlene Modelle**: Modelle, die Sie herunterladen können. Filtern Sie sie nach Kategorie (zum Beispiel **Programmieren**, **Bilder** oder **Kompakt**). Jede Karte zeigt die Downloadgröße und ob das Modell zu diesem Computer passt: **Passt gut**, **Knapp (langsamer)** oder **Passt nicht**, mit dem Grund in einer Zeile. Die besten tragen **Empfohlen für diesen Computer**.
- **Installierte Modelle**: die Modelle, die bereits auf diesem Computer sind. Das verwendete ist mit **Aktiv** gekennzeichnet.

Um ein Modell herunterzuladen, wählen Sie auf seiner Karte **Modell installieren**. Ein Balken zeigt den Fortschritt und nach einigen Sekunden die verbleibende Zeit. Sie können auch den Namen eines beliebigen Ollama-Modells oben in das Feld tippen und **Modell laden** wählen.

Zum Wechseln wählen Sie **Verwenden** (erster Reiter) oder **Dieses Modell verwenden** (zweiter Reiter). Um Speicherplatz freizugeben, wählen Sie bei einem installierten Modell **Löschen** und bestätigen.

In der Desktop-App zeigen installierte Modelle außerdem, wie gut sie sich für Web-Aufgaben eignen.

> **Hinweis:** Zum Herunterladen muss der Datenschutz-Schalter auf **Verbunden** stehen. Modelle, die bereits auf diesem Computer sind, funktionieren in jedem Modus. Nur der Administrator dieses StarkLLM kann Modelle installieren oder löschen; andere Konten wählen unter den installierten.

## Modelle in der Cloud {#cloud}

Neben dem Namen mancher Modelle steht die Marke **Cloud**. Zeigen Sie darauf, um zu lesen: „Läuft auf den Servern von Ollama, nicht auf diesem PC“. Ein solches Modell antwortet nicht auf Ihrem PC: Was Sie fragen, wird samt dem dazugehörigen Text an die Server von Ollama geschickt. Ein Modell ohne diese Marke läuft auf diesem PC. Die Marke steht in der Modellverwaltung, in den Einstellungen, in der Seitenleiste und im Systemstatus. Siehe auch [die drei Datenschutz-Modi](help:privacy#levels).

## Unzensierte Modelle {#uncensored}

Am Ende der Modellverwaltung steht ein geschlossener Eintrag, **Unzensierte Modelle**: „Modelle ohne Ablehnungen. Die Hinweise und die Modelle stehen auf einer eigenen Seite.“ Nichts öffnet sich von selbst. Klicken Sie darauf, um die Seite **Unzensiert** zu öffnen („Kein Filter. Ihre Verantwortung.“). Sie enthält diese Hinweise:

- **Was das ist**: Das sind Modelle, deren Ablehnungen von anderen Personen entfernt wurden. Sie antworten auf fast alles, auch auf falsche, schädliche oder illegale Dinge.
- **Wer sie gemacht hat**: Nicht StarkLLM. StarkLLM ist nur das Programm, in dem sie laufen. Der Hersteller steht auf jeder Karte. Weder wir noch der ursprüngliche Hersteller prüfen diese Modelle.
- **Das Gesetz**: Diese Modelle werden offen veröffentlicht, zum Beispiel auf Ollama und Hugging Face, unter einer offenen Lizenz. Das macht nicht jede Nutzung rechtmäßig. Das Recht Ihres Landes entscheidet, was Sie mit den Antworten tun dürfen.
- **Ihre Verantwortung**: Sie entscheiden, was Sie fragen und was Sie mit den Antworten tun.
- **Nur für Erwachsene**: Diese Modelle sind für Erwachsene. Sie sind nicht für Haushalte, in denen Kinder diesen PC benutzen.
- **Was eingeschaltet bleibt**: Die eigenen Rückfragen von StarkLLM vor dem Senden, Bezahlen und Löschen bleiben eingeschaltet. Das Modell läuft auf Ihrem PC.

Unter den Hinweisen listet **Die Modelle** die Modelle auf, die zu diesem PC passen, jeweils mit ihrem Hersteller und unserem Test. Auf einem PC ohne Grafikkarte oder mit weniger als 8 GB Grafikspeicher steht auf der Seite: „Für PCs ohne Grafikkarte oder mit weniger als 8 GB Grafikspeicher gibt es hier kein solches Modell: Das kleine Modell, das wir getestet haben, gab lebensgefährliche Antworten.“

StarkLLM wählt oder empfiehlt ein solches Modell nie von selbst. Ein Modell dieser Art trägt die Marke **unzensiert**. Zum Installieren klicken Sie auf **Modell installieren**. StarkLLM fragt dann noch einmal („Ein unzensiertes Modell installieren?“), zeigt die Warnung „Nicht für Fragen zu Gesundheit, Medizin oder Autofahren: In unserem Test hat ein solches Modell gefährliche Ratschläge gegeben.“ und installiert das Modell erst, wenn Sie „Ich bin erwachsen, habe das gelesen und bin selbst dafür verantwortlich, was ich damit tue.“ angehakt haben. Danach wählen Sie das Modell selbst aus.

## Modelleinstellungen {#settings}

Öffnen Sie **Einstellungen** > **Antworten und KI-Modell**.

Das Modell wählen Sie unter **KI-Modell**; die Liste zeigt, wie gut jedes Modell zu diesem Computer passt.

Der Schalter **Modell nach der Sprache meiner Nachricht wählen** ist von Anfang an eingeschaltet. Dann antwortet StarkLLM mit dem KI-Modell auf diesem Computer, das die Sprache Ihrer Nachricht am besten schreibt. Es wählt nur unter Modellen, die schon hier sind, lädt nichts herunter, und ein Modell, das Sie selbst gewählt haben, bleibt erhalten. Macht Ihr Modell in der Sprache des Chats viele Fehler, sagt das eine unauffällige Zeile über dem Chat und nennt ein besseres.

Alles Weitere steht im Teil **Für Fachleute**, der zuerst zugeklappt ist. Wählen Sie unter **Wo die KI läuft**:

- **Auf diesem Computer**: Das Modell läuft auf diesem Computer.
- **Online oder andere**: ein Onlinedienst oder ein anderes Programm, das dieselbe Schnittstelle spricht. Geben Sie **Adresse**, **Schlüssel** und **Modell** ein, oder beginnen Sie mit einer der **Vorgaben**. Liegt die Adresse nicht auf diesem Computer, warnt StarkLLM, dass Ihre Fragen und die dafür gefundenen Textstellen aus Ihren Dokumenten an diesen Dienst gesendet werden, und der Chat zeigt das an, solange er aktiv ist. Onlinedienste funktionieren nicht, solange der [Datenschutz-Schalter](help:privacy#levels) auf Offline oder Vertraulich steht. Die Desktop-App bewahrt den Schlüssel im geschützten Schlüsselspeicher dieses Computers auf und zeigt ihn nie wieder an; er ist nicht Teil einer Sicherung. Nichts ändert sich, bevor Sie **Speichern und diese KI nutzen** wählen.

Darunter können Sie die Antworten feiner einstellen:

- **Kreativität**: Höhere Werte machen Antworten kreativer, niedrigere vorhersehbarer.
- **Wortvielfalt**: bestimmt, wie abwechslungsreich die Wortwahl ist.
- **Längste Antwort**: die längste erlaubte Antwort. Lassen Sie das Feld leer, um die eigene Grenze des Modells zu verwenden.

Eine Änderung dieser Werte wird sofort gespeichert. **Zurücksetzen** stellt die üblichen Werte wieder her.

## Websuche mit eigenem Schlüssel {#web-search-key}

Für erfahrene Nutzer, ebenfalls im Teil **Für Fachleute** und nur in der Desktop-App. Sie können Ihre [Websuchen](help:chat#options) von einem offiziellen Suchdienst beantworten lassen: **Brave Search** oder **Mojeek**. Dafür brauchen Sie einen Schlüssel dieses Dienstes; der Link zu seiner Seite steht in den Einstellungen.

- Wenn die **Websuche** an ist, fragt StarkLLM zuerst diesen Dienst. Ist der Schlüssel falsch oder aufgebraucht oder antwortet der Dienst nicht, sagt der Chat das, und StarkLLM sucht wie bisher ohne Ihren Schlüssel im Web.
- Der Dienst erhält Ihre Frage und Ihren Schlüssel, aber keine Dokumente und nichts anderes aus dem Chat. Er kann Ihnen dafür Geld berechnen. StarkLLM verdient daran nichts.
- Die gefundenen Seiten stehen unter der Antwort. Die Dienste erlauben nicht, sie aufzubewahren: Wenn Sie den Chat später wieder öffnen, ist nur noch die Antwort da. Auch ein Export des Chats enthält sie nicht.
- Der Schlüssel liegt im geschützten Schlüsselspeicher dieses Computers. Er wird nie wieder angezeigt und ist nicht Teil einer Sicherung. **Schlüssel entfernen** löscht ihn.
- **Schlüssel testen** macht eine Suche nach dem Wort „test“. Nichts wird gesendet, solange der [Datenschutz-Schalter](help:privacy#levels) auf Offline oder Vertraulich steht.
