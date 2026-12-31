---
title: Datenschutz-Schalter und Netzwerk
summary: Wählen Sie Verbunden, Offline oder Vertraulich, sehen Sie, was jeder Modus blockiert, und prüfen Sie jede Verbindung, die StarkLLM herstellt.
keywords: Datenschutz, Privatsphäre, offline, vollständig offline, vertraulich, verbunden, Internet, Netzwerk, Verbindungen, Telemetrie, Cookies, Website-Regeln, lokale Werkzeuge, Netzwerkprotokoll, Export
---

StarkLLM sendet nichts, solange Sie keine Online-Funktion einschalten. Die wenigen Ausnahmen stehen hier: die Modell-Downloads beim ersten Start, die Update-Prüfung (wenn Sie sie erlauben), Web-Aufgaben, die Sie starten, und die Telefonverbindung unterwegs über das StarkLLM-Relay. Mit dem Datenschutz-Schalter in der oberen Leiste trennen Sie alle Verbindungen auf einmal, und **Einstellungen** > **Datenschutz und Erlaubnisse** zeigt jede Verbindung, die die App hergestellt hat.

## Die drei Datenschutz-Modi {#levels}

Der Schalter sitzt auf jeder Seite am Ende der oberen Leiste. Er hat drei Stellungen:

- **Verbunden**: Die Internetfunktionen, die Sie eingeschaltet haben, sind erlaubt, zum Beispiel Websuche, Web-Aufgaben, Updates, Modell-Downloads, Online-KI-Anbieter und die Telefonverbindung.
- **Offline**: StarkLLM sendet nichts ins Internet. Websuche, Web-Aufgaben, Updates, Downloads, Online-KI-Anbieter, Werkzeug-Server und die Telefonverbindung sind aus. Alles auf diesem Computer funktioniert weiter: Chat, Dokumente, Suche und das KI-Modell.
- **Vertraulich**: wie Offline; zusätzlich führt StarkLLM keine Aufgaben in einem Projektordner aus, und seine Kopier-Schaltflächen legen nichts in die Zwischenablage. StarkLLM sendet Ihre Dokumente nie aus diesem Computer hinaus.

Halten Sie den Mauszeiger über eine Stellung, um zu lesen, was sie erlaubt. Ein privaterer Modus wird sofort eingestellt. Ein weniger privater Modus fragt zuerst: Wählen Sie **Zu „Verbunden“ wechseln** (oder **Zu „Offline“ wechseln**), um zu bestätigen, oder **Privat bleiben**, um den aktuellen Modus zu behalten. Offline und Vertraulich beenden auch, was in diesem Moment läuft: Downloads und Online-Antworten stoppen sofort. Zwei Ausnahmen: Eine Websuche, die schon läuft, kann noch einige Sekunden dauern, und mit Docker läuft ein schon begonnener Download der Engine selbst bis zum Ende. Der Schalter ist zugleich ein Abzeichen: Sein Wort zeigt jederzeit, in welchem Modus StarkLLM ist, **Verbunden**, **Offline** oder **Vertraulich**. Sein Hinweistext lautet: „Verbunden: Die Internetfunktionen, die Sie eingeschaltet haben, sind erlaubt (Websuche, Web-Aufgaben, Updates, Modell-Downloads, Online-KI-Anbieter, Telefonverbindung). Jede Verbindung steht unter Einstellungen > Datenschutz und Erlaubnisse.“ „Offline: Nichts geht ins Internet. Keine Websuche, keine Web-Aufgaben, keine Updates, keine Downloads, keine Online-KI-Anbieter, keine Werkzeug-Server und keine Telefonverbindung. Alles auf diesem PC funktioniert weiter.“ „Vertraulich: wie Offline, und StarkLLM führt außerdem keine Aufgaben in einem Projektordner aus und kopiert nichts in die Zwischenablage. Ihre Dokumente verlassen diesen PC nie.“

Der Modus bleibt nach einem Neustart erhalten und wird von der App und ihrer Engine durchgesetzt, nicht nur von der Seite. Solange Sie Offline oder Vertraulich sind, werden der Schalter **Websuche** und der Modus **Web-Aufgabe** im Chat als ausgeschaltet angezeigt; was Sie eingeschaltet hatten, kehrt zurück, wenn Sie wieder zu Verbunden wechseln.

> **Hinweis:** Der erste Start braucht einmal das Internet, um die Engine und ein KI-Modell herunterzuladen. Erledigen Sie das, bevor Sie zu Offline wechseln.

In der Desktop-App zeigt auch das Menü im Infobereich der Taskleiste den aktuellen Modus.

## Die Seite Datenschutz und Erlaubnisse {#settings}

Öffnen Sie **Einstellungen** > **Datenschutz und Erlaubnisse**. Dort finden Sie:

- **Datenschutz-Modus**: denselben Schalter wie in der oberen Leiste, mit einer kurzen Erklärung.
- **Was jeder Modus blockiert**: eine Tabelle, die Funktion für Funktion zeigt, was in jedem Modus **Erlaubt** und was **Ausgeschaltet** ist.
- In der Desktop-App den Abschnitt zu **Lucy by StarkLLM**, dem Browserfenster für Web-Aufgaben: **Seine Cookies und Anmeldungen löschen**, Ihre Wahl für **Cookie-Banner in Web-Aufgaben** (**Annehmen**, **Nur notwendige** oder noch nicht entschieden), die Website-Regeln, die Sie festgelegt haben („immer erlaubt“ oder „nie“, jeweils mit **Entfernen**), **Lokale Werkzeuge auf diesem Computer** und **Geplante Web-Aufgaben**. Siehe [Web-Aufgaben](help:web-tasks).
- **Verbindungen**: die Liste aller ausgehenden Verbindungen der App und ihrer Engine, mit Zeit, Ziel, Zweck, Größe und Ergebnis.

Über der Liste können Sie **Alle** Verbindungen anzeigen, nur die, die **Haben den Computer verlassen**, oder nur die, die **Blockiert** wurden. Entfernen Sie das Häkchen bei **Live**, damit sich die Liste nicht mehr aktualisiert, aktualisieren Sie sie mit **Aktualisieren** von Hand, exportieren Sie sie als **CSV** oder **JSON**, oder löschen Sie sie mit **Liste leeren**.

Die Liste zeigt den Host und die Größe, nie eine Seitenadresse, einen Suchbegriff oder einen Dateinamen. Sie wird nur auf diesem Computer aufbewahrt. StarkLLM sendet in keinem Modus Nutzungsdaten (Telemetrie).

Programme, die StarkLLM nicht steuert, etwa Ollama selbst, Docker oder Ihr eigener Browser, stehen nicht in dieser Liste.

Das Protokoll der StarkLLM-Engine nennt ein Dokument nur mit einer Nummer, nicht mit seinem Namen oder seinem Ordner. Das Protokoll der Engine ohne Docker behält nur ihre letzten drei Starts.
