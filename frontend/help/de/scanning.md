---
title: Briefe scannen
summary: Scannen Sie einen Brief mit einem Scanner in Ihrem Heimnetz, lassen Sie Ihren Scanner in einen Ordner speichern oder fotografieren Sie ihn mit dem Telefon, und erhalten Sie gut lesbare Seiten.
keywords: Scan, Scanner, Brief scannen, Netzwerkscanner, Drucker, Multifunktionsgerät, Einzug, Glas, beide Seiten, doppelseitig, Seiten, PDF, Foto, Telefon, Kamera, dpi, Adresse, IP-Adresse
---

Es gibt drei Wege, einen Brief aus Papier in StarkLLM zu bringen. Jeder endet im **Posteingang**, wo der Brief wie jedes andere Dokument gelesen wird.

1. **Brief scannen** im **Posteingang**: Ein Scanner in Ihrem Heimnetz scannt direkt in StarkLLM, ohne dass Sie einen Treiber installieren müssen.
2. **Briefe aus einem Ordner**: Ihr Scanner oder seine eigene App speichert in einen Ordner, und StarkLLM holt die Briefe von dort ab.
3. **Ein Foto mit dem Telefon**: Die StarkLLM-App für Android sendet das Foto an diesen Computer.

## Mit der Scan-Schaltfläche scannen {#scan}

Viele Netzwerkscanner und Multifunktionsdrucker der letzten zehn Jahre können direkt in StarkLLM scannen. Scanner und dieser Computer müssen im selben Heimnetz sein, und der Datenschutz-Schalter muss auf **Verbunden** stehen.

1. Öffnen Sie den **Posteingang** und wählen Sie **Brief scannen**.
2. StarkLLM sucht einige Sekunden lang nach Scannern in Ihrem Heimnetz. Wählen Sie Ihren aus der Liste. Beim ersten Mal wird ein im Netz gefundener Scanner für das nächste Mal in die Liste aufgenommen.
3. Wählen Sie unter **Wo liegt der Brief?** entweder **Auf dem Glas** oder **Im Einzug**. Beim Einzug können Sie **Beide Seiten** anhaken, wenn Ihr Scanner beide Seiten scannen kann. Wählen Sie **Grau (zum Lesen am besten)** oder **Farbe** und den **Arbeitsbereich**, der den Brief erhält.
4. Legen Sie den Brief so ein, wie es das Fenster zeigt, und wählen Sie **Scannen**. Die Seiten erscheinen als kleine Bilder.
5. Prüfen Sie die Seiten. **Drehen** dreht eine Seite, **Weiter nach vorn** und **Weiter nach hinten** ändern die Reihenfolge, **Entfernen** nimmt eine Seite heraus. Mit **Weitere Seiten scannen** kommen die nächsten Seiten zum selben Brief.
6. Wählen Sie **In den Posteingang legen**. Alle Seiten werden zu einem PDF, und StarkLLM beginnt, es zu lesen.

Wenn Sie das Fenster vor **In den Posteingang legen** schließen, werden die Seiten verworfen. Von einem unfertigen Scan bleibt nichts erhalten.

### Wenn kein Scanner gefunden wird {#find}

Manche Scanner antworten nicht auf die Suche, oder das Heimnetz gibt sie nicht weiter. Geben Sie dann die Adresse des Scanners bei **Adresse des Scanners, zum Beispiel 192.168.1.40** ein und wählen Sie **Scanner hinzufügen**. Die Adresse steht auf dem Display des Scanners oder auf seiner Netzwerkseite oder in der Geräteliste Ihres Heimrouters. Verwendet Ihr Scanner einen anderen Port, hängen Sie ihn nach einem Doppelpunkt an, zum Beispiel `192.168.1.40:8080`.

Prüfen Sie auch, ob der Scanner eingeschaltet und mit demselben Netzwerk wie dieser Computer verbunden ist und ob es kein Gastnetz ist. Kann Ihr Scanner nicht über das Netzwerk scannen, nutzen Sie stattdessen [Briefe aus einem Ordner](help:letters-in#folder).

Nur der Administrator dieses StarkLLM (sein erstes Konto) kann einen Scanner hinzufügen oder mit **Scanner entfernen** (dem Papierkorb neben seinem Namen) aus der Liste nehmen. Jeder kann mit einem Scanner scannen, der in der Liste steht.

### Meldungen des Scanners {#messages}

- **Der Einzug ist leer**: Legen Sie die Seiten in den Einzug und wählen Sie erneut **Scannen**.
- **Papierstau im Scanner** oder **Der Deckel oder der Einzug des Scanners ist offen**: Beheben Sie den Stau oder schließen Sie den Deckel am Scanner selbst und scannen Sie dann erneut.
- **Der Scanner ist beschäftigt**: Jemand anderes scannt oder druckt gerade. Warten Sie einen Moment.
- **Der Scanner antwortet nicht**: Er ist vielleicht ausgeschaltet, im Ruhezustand oder in einem anderen Netzwerk. Wecken Sie ihn auf und versuchen Sie es noch einmal.
- **Der Scanner meldet sich anders als zuvor**: Wenn Sie den Scanner ersetzt oder zurückgesetzt haben, nehmen Sie ihn aus der Liste und fügen Sie ihn erneut hinzu. Wenn nicht, fragen Sie die Person, die Ihr Netzwerk betreut, bevor Sie weitermachen.

> **Hinweis:** Die Scan-Schaltfläche spricht nur mit dem Scanner in Ihrem Heimnetz. Ihre Seiten gehen vom Scanner zu diesem Computer und nirgendwohin sonst. StarkLLM weist Adressen im Internet zurück. Bei **Offline** und **Vertraulich** ist die Scan-Schaltfläche ausgeschaltet; wechseln Sie zu **Verbunden**, um sie zu nutzen.

## In einen Ordner scannen {#folder}

Fast jeder Scanner kann in einen Ordner speichern, entweder mit seinen eigenen Tasten („Scan in Ordner“ oder „Scan an PC“) oder mit dem Programm oder der App, die dabei war. Stellen Sie ein, dass PDF-Dateien in einen Ordner auf diesem Computer gespeichert werden, öffnen Sie dann **Einstellungen** > **Dokumente und Briefe** > **Briefe aus einem Ordner** und fügen Sie diesen Ordner hinzu. Jeder neue Scan darin erscheint von selbst im **Posteingang**. Siehe [Briefe aus einem Ordner](help:letters-in#folder).

## Einen Brief mit dem Telefon fotografieren {#phone}

Mit der StarkLLM-App für Android, die mit diesem Computer gekoppelt ist, können Sie einen Brief fotografieren und senden. Der Computer liest das Foto; siehe [Ein Foto oder Dokument senden](help:phone#phone).

## Gut lesbare Seiten {#tips}

StarkLLM liest jedes Wort auf diesem Computer. Je besser die Seite, desto weniger Fehler bei Namen, Beträgen und Daten.

- Scannen Sie in Grau mit 300 dpi. Farbe ist nur für farbige Formulare nötig; sie macht die Datei größer, ohne besser lesbar zu sein.
- Scannen Sie die ganze Seite mit einem schmalen weißen Rand, glatt und ohne Falte über dem Text.
- Ein Brief pro Scan. Ein Brief mit mehreren Seiten ist in Ordnung: Scannen Sie alle seine Seiten zusammen.
- Für ein Foto: Tageslicht von der Seite, kein Blitz, das Telefon gerade über der Seite und die Seite auf einem dunklen Tisch, damit ihre Ränder deutlich zu sehen sind.

Arabische und persische Briefe werden weniger zuverlässig gelesen als englische und deutsche. Bitte vergleichen Sie Namen, Beträge und Daten mit dem Brief aus Papier, wie [Fotos und Scans lesen](help:letters-in#ocr) erklärt.
