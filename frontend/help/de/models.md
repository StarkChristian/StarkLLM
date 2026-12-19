---
title: KI-Modelle
summary: Wählen, laden und entfernen Sie KI-Modelle in der Modellverwaltung, sehen Sie, welche zu diesem PC passen, und stellen Sie ein, wie Antworten erzeugt werden.
keywords: Modell, Modelle, KI-Modell, Modellverwaltung, Model Hub, Modell herunterladen, installieren, Modell löschen, Modell wechseln, Ollama, Cloud, API-Schlüssel, Temperatur, Grafikkarte, GPU, Arbeitsspeicher, empfohlen
---

StarkLLM antwortet mit einem KI-Modell, das auf diesem PC läuft. Beim ersten Start wählt die Desktop-App ein Modell, das zu Ihrer Hardware passt, und die Übersicht erklärt diese Wahl einmal. Sie können das Modell jederzeit wechseln.

## Die Modellverwaltung {#hub}

Öffnen Sie die Modellverwaltung mit der Schaltfläche **KI-Modell** unten in der Seitenleiste (sie zeigt das verwendete Modell), oder drücken Sie `Ctrl+K` und wählen Sie **Modelle verwalten und wechseln**.

Oben zeigt die Modellverwaltung **Dieser PC** (Arbeitsspeicher, Grafikkarte, freier Speicherplatz) und welches Modell StarkLLM dafür empfiehlt und warum. Sie nennt möglicherweise auch ein Modell **Für Fragen zu Bildern**.

Die Modellverwaltung hat zwei Reiter:

- **Empfohlene Modelle**: Modelle, die Sie herunterladen können. Filtern Sie sie nach Kategorie (zum Beispiel **Programmieren**, **Bilder** oder **Kompakt**). Jede Karte zeigt die Downloadgröße und ob das Modell zu diesem PC passt: **Passt gut**, **Knapp (langsamer)** oder **Passt nicht**, mit dem Grund in einer Zeile. Die besten tragen **Empfohlen für diesen PC**.
- **Installierte Modelle**: die Modelle, die bereits auf diesem PC sind. Das verwendete ist mit **Aktiv** gekennzeichnet.

Um ein Modell herunterzuladen, wählen Sie auf seiner Karte **Modell installieren**. Ein Balken zeigt den Fortschritt und nach einigen Sekunden die verbleibende Zeit. Sie können auch den Namen eines beliebigen Ollama-Modells oben in das Feld tippen und **Modell laden** wählen.

Zum Wechseln wählen Sie **Verwenden** (erster Reiter) oder **Dieses Modell verwenden** (zweiter Reiter). Um Speicherplatz freizugeben, wählen Sie bei einem installierten Modell **Löschen** und bestätigen.

In der Desktop-App zeigen installierte Modelle außerdem, wie gut sie sich für Web-Aufgaben eignen.

> **Hinweis:** Zum Herunterladen muss der Datenschutz-Schalter auf **Verbunden** stehen. Modelle, die bereits auf diesem PC sind, funktionieren in jedem Modus. Nur der Administrator dieses StarkLLM kann Modelle installieren oder löschen; andere Konten wählen unter den installierten.

## Modelleinstellungen {#settings}

Öffnen Sie **Einstellungen** > **Antworten und KI-Modell** > **Modell**.

Unter **Wo die KI rechnet** wählen Sie:

- **Lokal mit Ollama**: Das Modell läuft auf diesem PC. Wählen Sie es unter **Lokales Ollama-Modell** aus; die Liste zeigt, wie gut jedes Modell zu diesem PC passt.
- **Eigene oder Cloud-API**: ein Onlinedienst oder ein anderes Programm, das dieselbe Schnittstelle spricht. Geben Sie **Basis-URL**, **API-Schlüssel** und **Modell-ID** ein, oder beginnen Sie mit einer der **Vorgaben**. Liegt die Adresse nicht auf diesem PC, warnt StarkLLM, dass Ihre Fragen und die dafür gefundenen Textstellen aus Ihren Dokumenten an diesen Dienst gesendet werden, und der Chat zeigt das an, solange er aktiv ist. Onlinedienste funktionieren nicht, solange der [Datenschutz-Schalter](help:privacy#levels) auf Offline oder Vertraulich steht. Die Desktop-App bewahrt den Schlüssel im geschützten Schlüsselspeicher dieses Computers auf und zeigt ihn nie wieder an; er ist nicht Teil einer Sicherung.

Darunter können Sie die Antworten feiner einstellen:

- **Temperatur**: Höhere Werte machen Antworten kreativer, niedrigere vorhersehbarer.
- **Top P**: bestimmt, wie abwechslungsreich die Wortwahl ist.
- **Maximale Tokens**: die längste erlaubte Antwort. Lassen Sie das Feld leer, um die eigene Grenze des Modells zu verwenden.

Wählen Sie **Einstellungen speichern**, um Ihre Änderungen zu behalten, oder **Auf Standard zurücksetzen**, um zu den Standardwerten zurückzukehren.
