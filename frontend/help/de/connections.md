---
title: Verbindungen, lokale Werkzeuge und andere Programme
summary: Verbinden Sie StarkLLM mit Apps auf diesem Computer, fügen Sie eigene Werkzeug-Server (MCP) hinzu und lassen Sie andere Programme StarkLLM mit einem Schlüssel nutzen.
keywords: Verbindungen, Apps, Programme, MCP, Werkzeug-Server, Werkzeuge, Tools, lokale Werkzeuge, mcpb, Paket, installieren, Obsidian, Zotero, Blender, andere Programme, API, VS Code, Cursor, Schlüssel, Integration, n8n
---

StarkLLM kann mit anderen Programmen auf diesem Computer zusammenarbeiten. Dafür gibt es unter **Einstellungen** > **Apps und Werkzeuge** drei Seiten: **Verbindungen**, **Lokale Werkzeuge** und **Andere Programme**. Verbindungen und Werkzeug-Server brauchen die Desktop-App, und sie sind gestoppt, solange der Datenschutz-Schalter auf Offline oder Vertraulich steht.

## Eine App verbinden {#connections}

**Verbindungen** listet fertige Verbindungen zu beliebten Apps auf. StarkLLM installiert selbst, was dafür nötig ist. Jeder Eintrag zeigt die Systeme, auf denen er läuft, und die Liste enthält zum Beispiel Paperless-ngx, Nextcloud, Time, MarkItDown und Docling. Eine Verbindung, die Dateien liest, erhält nur die Dateien in den Ordnern, die Sie gewählt haben. Eine Nextcloud im Internet ist nur mit https erlaubt.

1. Öffnen Sie **Einstellungen** > **Apps und Werkzeuge** > **Verbindungen**.
2. Suchen Sie die App und klicken Sie auf **Installieren**. Lesen Sie **Bevor Sie beginnen**: Bei manchen Apps ist zuerst ein Schritt in der App selbst nötig.
3. Füllen Sie das Formular aus, wählen Sie zum Beispiel mit **Ordner wählen…** einen Ordner, und klicken Sie dann auf **Installieren und verbinden**.
4. Nach der Installation ist jedes Werkzeug der Verbindung ausgeschaltet. Schalten Sie nur die Werkzeuge ein, die Sie möchten.

Wenn die KI im Chat ein Werkzeug verwenden will, fragt sie Sie zuerst. Werkzeuge, die nur lesen, können Sie für eine Sitzung erlauben. Werkzeuge, die etwas ändern, ausführen, senden oder löschen, fragen jedes Mal und zeigen alles, was sie senden würden. Passwörter und Schlüssel werden in der Windows-Anmeldeinformationsverwaltung aufbewahrt.

Hat eine Antwort in einem Chat Ihre Dokumente, eine Webseite oder eine Websuche verwendet, fragt StarkLLM in diesem Chat genauer nach: Ein Werkzeug, das etwas ändert, ausführt, sendet oder löscht, braucht zusätzlich Ihr Häkchen bei **Ich habe die Argumente geprüft und möchte, dass dies ausgeführt wird.**, und ein Werkzeug, das nur liest, fragt erneut, auch wenn Sie es für die Sitzung erlaubt haben. Seit Version 2.9.1 gilt das auch für eine Antwort, die Sie gerade erhalten haben, nicht nur für Chats, die Sie später erneut öffnen.

Sie können auch eine verpackte Verbindung (eine .mcpb-Datei) mit **.mcpb-Datei wählen …** installieren oder sie auf die Seite ziehen. StarkLLM zeigt zuerst, was sie enthält; installieren Sie sie nur, wenn Sie der Quelle vertrauen.

**Aufrufprotokoll anzeigen** listet jeden Werkzeugaufruf auf. **Alle Verbindungen stoppen** beendet alle laufenden Verbindungen auf einmal und vergisst die Werkzeuge, die Sie für diese Sitzung erlaubt haben.

## Lokale Werkzeuge {#local-tools}

**Einstellungen** > **Apps und Werkzeuge** > **Lokale Werkzeuge** ist für Werkzeug-Server (MCP), die Sie selbst hinzufügen.

- **Die KI darf um Werkzeuge bitten** lässt die KI die eigenen Nur-Lese-Werkzeuge von StarkLLM anfordern, etwa um die Dateien eines Arbeitsbereichs aufzulisten oder die Wissensdatenbank zu durchsuchen. Jeder Aufruf braucht Ihre Bestätigung.
- Klicken Sie unter **Werkzeug-Server (MCP) auf diesem Computer** auf **Werkzeug-Server hinzufügen**. Tragen Sie unter **Name** einen Namen ein und wählen Sie entweder **Ein Programm, das StarkLLM startet** oder **Ein Server, der schon auf diesem Computer läuft (Adresse)**. Klicken Sie auf **Hinzufügen und starten**.

Ein Werkzeug-Server ist ein eigenständiges Programm: Er läuft mit Ihren Rechten und darf das Internet nutzen. Fügen Sie nur Server hinzu, denen Sie vertrauen. Jeder Server lässt sich mit **Stoppen** anhalten, mit **Starten** starten und mit **Entfernen** löschen. Ändern sich die Werkzeuge eines Servers, werden sie ausgeschaltet, bis Sie auf **Ich habe die Änderungen geprüft** klicken.

## Andere Programme StarkLLM nutzen lassen {#other-apps}

Mit **Einstellungen** > **Apps und Werkzeuge** > **Andere Programme** können Programme auf diesem Computer, etwa VS Code, Cursor, KI-Assistenten mit MCP-Unterstützung oder Ihre eigenen Skripte, Ihre Dokumente durchsuchen und Fragen dazu stellen. Sie können nichts ändern oder löschen.

1. Schalten Sie **Andere Programme erlauben** ein. Nur der Administrator kann das ändern.
2. Tippen Sie unter **Schlüssel** einen Namen wie „VS Code“ ein und klicken Sie auf **Schlüssel erstellen**. Kopieren Sie den Schlüssel jetzt: StarkLLM kann ihn nicht noch einmal anzeigen.
3. Kopieren Sie unter **Programm einrichten** die fertige Einstellung für Ihr Programm.

> **Hinweis:** Was ein Programm liest, verlässt StarkLLM. Ein Cloud-Assistent sendet die gelesenen Textstellen an seinen Anbieter. Verbinden Sie nur Programme, denen Sie vertrauen.

Um ein Programm auszusperren, löschen Sie seinen Schlüssel (**Schlüssel löschen**) oder schalten Sie **Andere Programme erlauben** aus.

## Ihr eigenes n8n {#n8n}

**Einstellungen** > **Apps und Werkzeuge** > **Lokale Werkzeuge** > **Ihr eigenes n8n** verbindet StarkLLM über den MCP-Zugang von n8n mit Ihrem eigenen n8n. Der Assistent arbeitet dann für Sie in n8n, ohne in der Seite von n8n zu klicken.

1. Öffnen Sie in n8n **Settings › AI › Instance level MCP** und klicken Sie auf **Enable**. Wählen Sie unter **Connect a client** das Zugriffstoken (API key), nicht OAuth, und kopieren Sie es. n8n zeigt es nur einmal.
2. Schalten Sie in jedem Workflow, den der Assistent sehen darf, in den Workflow-Einstellungen **Available in MCP** ein. Neue Workflows, die der Assistent erstellt, haben es. Findet der Assistent keine Workflows, ist noch keiner in MCP verfügbar; kaputt ist nichts.
3. Geben Sie in StarkLLM die Adresse von n8n (meist http://127.0.0.1:5678) und das Token ein und klicken Sie auf **Verbinden**. Sie können auch das ganze JSON, das n8n unter **Connect a client** zeigt, in das Adressfeld einfügen; StarkLLM übernimmt daraus Adresse und Token.

Im Chat können Sie den Assistenten nun bitten, Workflows aufzulisten, zu erklären, zu erstellen, zu ändern, auszuführen und zu testen. Auflisten, Erklären, Erstellen und Ändern geschehen ohne Nachfrage. Einen Workflow ausführen, ihn testweise ausführen, ihn einschalten und ihn löschen wartet immer auf Ihr **Bestätigen und ausführen** im Chat. Die Karte zeigt den Namen des Workflows und sagt, was geschehen wird: Ein Lauf nutzt Ihre echten Dienste und kann senden, veröffentlichen, bezahlen oder Daten ändern; ein Testlauf nutzt Testdaten für Auslöser, Anmeldungen und Webanfragen, und seine übrigen Schritte laufen echt.

- **Sicherungen:** Vor jeder Änderung, Löschung oder Wiederherstellung speichert StarkLLM den Workflow als Datei in seinem Datenordner (die letzten 20 Fassungen jedes Workflows). Unter dem Ergebnis im Chat stellt **Fassung von vor dieser Änderung wiederherstellen** sie wieder her. Die Seite listet die Sicherungen jedes Workflows mit ihrer Zeit; **Wiederherstellen** setzt eine nach Ihrer Bestätigung zurück. Ein gelöschter Workflow kommt als neuer Workflow zurück, ausgeschaltet; der alte bleibt im Archiv von n8n.
- **Geprüft:** Nach jeder Änderung liest StarkLLM den Workflow aus n8n zurück und meldet nur, was es zurückgelesen hat.
- **Verbindung:** Beim Öffnen dieser Seite prüft StarkLLM, ob n8n antwortet; **Neu verbinden** prüft erneut. Lief n8n nicht, kommt die Verbindung innerhalb weniger Minuten von selbst zurück. Lehnt n8n das gespeicherte Token ab (das passiert, wenn n8n neu startet), entfernt StarkLLM es: Erstellen Sie in n8n ein neues Token und fügen Sie es hier ein.
- **Wo:** Nur eine Adresse auf diesem Computer oder in Ihrem Heimnetz oder ein Host, den Sie unter **Weitere Hosts** hinzufügen (nur https). Das Token liegt in der Windows-Anmeldeinformationsverwaltung.

> **Hinweis:** n8n ist ein eigenständiges Programm seiner eigenen Hersteller. StarkLLM enthält es nicht und installiert es nicht; Sie betreiben Ihr eigenes n8n. Verwenden Sie eine aktuelle Version von n8n (2.50.19 oder neuer, 3.7.5 oder neuer oder 3.8.1 oder neuer) und halten Sie sie auf dem neuesten Stand: Die Hersteller veröffentlichen regelmäßig Korrekturen.
