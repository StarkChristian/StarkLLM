---
title: Verbindungen, lokale Werkzeuge und andere Programme
summary: Verbinden Sie StarkLLM mit Apps auf diesem PC, fügen Sie eigene Werkzeug-Server (MCP) hinzu und lassen Sie andere Programme StarkLLM mit einem Schlüssel nutzen.
keywords: Verbindungen, Apps, Programme, MCP, Werkzeug-Server, Werkzeuge, Tools, lokale Werkzeuge, mcpb, Paket, installieren, Obsidian, Zotero, Blender, andere Programme, API, VS Code, Cursor, Schlüssel, Integration
---

StarkLLM kann mit anderen Programmen auf diesem PC zusammenarbeiten. Dafür gibt es unter **Einstellungen** > **Apps und Verbindungen** drei Seiten: **Verbindungen**, **Lokale Werkzeuge** und **Andere Programme**. Verbindungen und Werkzeug-Server brauchen die Desktop-App, und sie sind gestoppt, solange der Datenschutz-Schalter auf Offline oder Vertraulich steht.

## Eine App verbinden {#connections}

**Verbindungen** listet fertige Verbindungen zu beliebten Apps auf. StarkLLM installiert selbst, was dafür nötig ist.

1. Öffnen Sie **Einstellungen** > **Apps und Verbindungen** > **Verbindungen**.
2. Suchen Sie die App und klicken Sie auf **Installieren**. Lesen Sie **Bevor Sie beginnen**: Bei manchen Apps ist zuerst ein Schritt in der App selbst nötig.
3. Füllen Sie das Formular aus, wählen Sie zum Beispiel mit **Ordner wählen…** einen Ordner, und klicken Sie dann auf **Installieren und verbinden**.
4. Nach der Installation ist jedes Werkzeug der Verbindung ausgeschaltet. Schalten Sie nur die Werkzeuge ein, die Sie möchten.

Wenn die KI im Chat ein Werkzeug verwenden will, fragt sie Sie zuerst. Werkzeuge, die nur lesen, können Sie für eine Sitzung erlauben. Werkzeuge, die etwas ändern, ausführen, senden oder löschen, fragen jedes Mal und zeigen alles, was sie senden würden. Passwörter und Schlüssel werden in der Windows-Anmeldeinformationsverwaltung aufbewahrt.

Sie können auch eine verpackte Verbindung (eine .mcpb-Datei) mit **.mcpb-Datei wählen …** installieren oder sie auf die Seite ziehen. StarkLLM zeigt zuerst, was sie enthält; installieren Sie sie nur, wenn Sie der Quelle vertrauen.

**Aufrufprotokoll anzeigen** listet jeden Werkzeugaufruf auf. **Alle Verbindungen stoppen** beendet alle laufenden Verbindungen auf einmal und vergisst die Werkzeuge, die Sie für diese Sitzung erlaubt haben.

## Lokale Werkzeuge {#local-tools}

**Einstellungen** > **Apps und Verbindungen** > **Lokale Werkzeuge** ist für Werkzeug-Server (MCP), die Sie selbst hinzufügen.

- **Lokale Werkzeuge erlauben** lässt die KI die eigenen Nur-Lese-Werkzeuge von StarkLLM anfordern, etwa um die Dateien eines Arbeitsbereichs aufzulisten oder die Wissensdatenbank zu durchsuchen. Jeder Aufruf braucht Ihre Bestätigung.
- Klicken Sie unter **Werkzeug-Server (MCP) auf diesem PC** auf **Werkzeug-Server hinzufügen**. Tragen Sie unter **Name** einen Namen ein und wählen Sie entweder **Ein Programm, das StarkLLM startet** oder **Ein Server, der schon auf diesem PC läuft (Adresse)**. Klicken Sie auf **Hinzufügen und starten**.

Ein Werkzeug-Server ist ein eigenständiges Programm: Er läuft mit Ihren Rechten und darf das Internet nutzen. Fügen Sie nur Server hinzu, denen Sie vertrauen. Jeder Server lässt sich mit **Stoppen** anhalten, mit **Starten** starten und mit **Entfernen** löschen. Ändern sich die Werkzeuge eines Servers, werden sie ausgeschaltet, bis Sie auf **Ich habe die Änderungen geprüft** klicken.

## Andere Programme StarkLLM nutzen lassen {#other-apps}

Mit **Einstellungen** > **Apps und Verbindungen** > **Andere Programme** können Programme auf diesem PC, etwa VS Code, Cursor, KI-Assistenten mit MCP-Unterstützung oder Ihre eigenen Skripte, Ihre Dokumente durchsuchen und Fragen dazu stellen. Sie können nichts ändern oder löschen.

1. Schalten Sie **Andere Programme erlauben** ein. Nur der Administrator kann das ändern.
2. Tippen Sie unter **Schlüssel** einen Namen wie „VS Code“ ein und klicken Sie auf **Schlüssel erstellen**. Kopieren Sie den Schlüssel jetzt: StarkLLM kann ihn nicht noch einmal anzeigen.
3. Kopieren Sie unter **Programm einrichten** die fertige Einstellung für Ihr Programm.

> **Hinweis:** Was ein Programm liest, verlässt StarkLLM. Ein Cloud-Assistent sendet die gelesenen Textstellen an seinen Anbieter. Verbinden Sie nur Programme, denen Sie vertrauen.

Um ein Programm auszusperren, löschen Sie seinen Schlüssel (**Schlüssel löschen**) oder schalten Sie **Andere Programme erlauben** aus.
