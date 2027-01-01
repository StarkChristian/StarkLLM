---
title: StarkLLM vom Telefon aus nutzen
summary: Koppeln Sie die StarkLLM-App für Android mit diesem Computer, um zu Hause oder unterwegs Fragen zu Ihren Dokumenten zu stellen und Fotos von Briefen zu senden.
keywords: Telefon, Handy, Smartphone, Android, mobil, App, koppeln, QR-Code, Heimnetz, WLAN, unterwegs, Relay, Foto, Kamera, Begleit-App
---

Mit der StarkLLM-App für Android können Sie vom Telefon aus Fragen zu Ihren Dokumenten stellen und Fotos von Briefen senden. Ihre Dokumente und das KI-Modell bleiben auf diesem Computer: Das Telefon verbindet sich verschlüsselt damit, und erst nachdem Sie es gekoppelt haben. Die Telefonverbindung richten Sie in der Desktop-App unter **Einstellungen** > **Telefon** ein.

## Ihr Telefon koppeln {#phone}

1. Installieren Sie die StarkLLM-App auf Ihrem Android-Telefon. Die App ist bei Google Play vorerst in einem geschlossenen Test; die Seite **Telefon** erklärt, wie Sie teilnehmen.
2. Verbinden Sie das Telefon mit demselben WLAN wie diesen Computer.
3. Öffnen Sie auf dem Computer **Einstellungen** > **Telefon**. Klicken Sie neben **Ein Telefon im Heimnetz zulassen** auf **Einschalten**. Fragt Windows, ob StarkLLM in Netzwerken erreichbar sein darf, erlauben Sie es nur für private Netzwerke (Ihr Zuhause).
4. Klicken Sie unter **Telefon koppeln** auf **QR-Code anzeigen** und scannen Sie ihn mit der StarkLLM-App. Der Code funktioniert nur einmal und nur kurze Zeit; ist er abgelaufen, lassen Sie einen neuen anzeigen.
5. Telefon und Computer zeigen jetzt dieselben sechs Ziffern. Stimmen sie überein, drücken Sie auf dem Computer auf **Erlauben**. Ein Telefon ist erst gekoppelt, wenn Sie es erlauben; **Nicht erlauben** weist es ab. Tun Sie zwei Minuten lang nichts, wird das Koppeln abgebrochen.

Zeigen Sie den QR-Code nur Ihrem eigenen Telefon: Wer ihn scannt, kann StarkLLM aus Ihrem Heimnetz nutzen. Bis zu zehn Telefone lassen sich koppeln.

### Wenn das Telefon den Code nicht liest {#qr-tips}

- Halten Sie das Telefon ruhig, mit dem ganzen Code im Bild, nicht zu nah und nicht zu weit weg.
- Ein sehr heller Bildschirm kann den Code überstrahlen. Stellen Sie den Bildschirm des Computers etwas dunkler.
- Der Code am Computer ist groß und hat einen weißen Rand. Lassen Sie den Rand frei: Verdecken Sie ihn nicht, und machen Sie das Fenster nicht so schmal, dass der Code klein wird.
- Nach etwa zehn Sekunden ohne Ergebnis schlägt die App das ebenfalls vor. Sie können auch die Kamera schließen und auf **Link einfügen** tippen. Am Computer gibt **Link kopieren** unter dem Code denselben Link wie der Code. Er gilt wie der Code nur einmal, verwenden Sie ihn also nur für Ihr eigenes Telefon.
- Hat der Computer das Telefon nicht angenommen, sagt die App das. Tippen Sie auf **Erneut scannen**, um die Kamera noch einmal zu öffnen. Ist der Code abgelaufen, zeigen Sie am Computer einen neuen an.
- Die Kamera öffnet sich nur, wenn Sie auf die Schaltfläche zum Scannen tippen, nicht von selbst.

### Was ein Telefon darf

Jedes gekoppelte Telefon steht unter **Gekoppelte Telefone**. Wählen Sie unter **Dieses Telefon darf:**

- **Nur fragen**: liest Arbeitsbereiche, Chats, Posteingang und Fristen und stellt Fragen. Es ändert nichts.
- **Fragen und Dokumente senden**: sendet zusätzlich Fotos und Dokumente, löscht Chats und markiert Fristen als erledigt.
- **Fragen, senden und diesen Computer verwalten**: startet zusätzlich eine Sicherung und kann StarkLLM vollständig offline schalten. Das Telefon fragt vorher nach Ihrem Fingerabdruck.

**Entfernen** trennt ein Telefon sofort. Es kann StarkLLM erst wieder erreichen, wenn Sie es erneut koppeln.

### Ein Foto oder Dokument senden

Das Telefon sendet ein Dokument oder Foto an diesen Computer, und der Computer liest es. Die App sagt Ihnen, wie es ausgegangen ist:

- Wenn der Computer es gelesen hat: „Der Computer hat es gelesen. Sie können jetzt danach fragen.“
- Wenn der Computer es nicht lesen kann: „Der Computer kann diese Datei nicht lesen.“ Das bleibt auf dem Bildschirm, bis Sie es schließen, denn keine Frage wird dieses Dokument finden.
- Eine Datei, die größer als 100 MB ist, wird nicht gesendet. Die App sagt es sofort: „Diese Datei ist größer als 100 MB. Der Computer nimmt sie nicht an.“
- In einem Chat erscheint ein Dokument, das Sie anhängen, als kleines Schild mit seinem Namen über dem Nachrichtenfeld, bis die Antwort auf Ihre nächste Frage da ist. Das Dokument geht mit dieser Frage mit, daher sieht der Computer es sich zuerst an.

Fotos werden auf dem Computer gelesen, in den Sprachen, die unter [Fotos und Scans lesen](help:letters-in#ocr) eingestellt sind. Wenn die Zahlen einer Antwort aus einem Foto oder Scan stammen könnten, zeigt die App unter der ersten Antwort dazu und auf der Seite mit ihren Quellen eine Zeile: „Aus einem Bild gelesen: Bitte prüfen Sie Beträge, Datumsangaben und Nummern am Original.“

### Fristen und Erinnerungen auf dem Telefon

Das Telefon zeigt die Fristen, die der Computer gefunden hat. Es behält außerdem die Fristen der nächsten 30 Tage, damit Erinnerungen auch kommen, wenn der Computer aus ist. **Erledigt** auf dem Telefon markiert die Frist auch auf dem Computer als erledigt, bei einem Telefon, das Dokumente senden darf. In der App können Sie unter **Erinnerungen an Fristen** Erinnerungen einschalten. Ist das Telefon zu Hause, fragt es den Computer alle paar Stunden. Ist der Computer aus, kommen die Erinnerungen trotzdem, aus der Liste, die das Telefon zuletzt gelesen hat. Es wird kein Cloud-Konto verwendet.

### Unterwegs

Ist die Telefonverbindung eingeschaltet, können Sie auch **Telefone unterwegs** einschalten. Setzen Sie dann bei jedem Telefon, das es nutzen darf, das Häkchen bei **Auch unterwegs (direkt oder über das Relay)**. Das Telefon erreicht diesen Computer dann auch aus anderen Netzen: direkt, wo die Netze es zulassen, sonst über das StarkLLM-Relay. Die Verbindung bleibt vom Telefon bis zu diesem Computer verschlüsselt; das Relay leitet nur verschlüsselte Daten weiter und sieht nie eine Frage, eine Antwort oder ein Dokument.

Zwei weitere Optionen erscheinen: **Zuerst eine direkte Verbindung versuchen (schneller; das Relay bleibt die Rückfallebene)** und **Einen Port am Router für direkte Verbindungen öffnen (UPnP / NAT-PMP)**; letztere ist aus, solange Sie sie nicht einschalten.

### Wenn sich das Telefon nicht verbindet

- Das Telefon erreicht StarkLLM nur, solange dieser Computer eingeschaltet ist und StarkLLM läuft.
- In den Datenschutz-Modi Offline und Vertraulich ist die Telefonverbindung geschlossen. Wechseln Sie zurück zu **Verbunden**, um sie wieder zu nutzen. Siehe [Datenschutz-Schalter](help:privacy).
- Klicken Sie neben **Ein Telefon im Heimnetz zulassen** auf **Ausschalten**, um die Verbindung für alle Telefone zu schließen.
- Eine geöffnete App merkt innerhalb von etwa 15 Sekunden, wenn der Computer weg ist, wieder da ist oder das Telefon entfernt hat. Hat der Computer das Telefon entfernt, sagt die App, dass es nicht mehr gekoppelt ist, und Sie koppeln es erneut.
