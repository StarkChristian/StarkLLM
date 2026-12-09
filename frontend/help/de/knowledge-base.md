---
title: Wissensdatenbank
summary: Lassen Sie StarkLLM ganze Ordner mit Dokumenten auf diesem PC lesen, halten Sie sie durchsuchbar und nutzen Sie sie in Ihren Antworten.
keywords: Wissensdatenbank, Wissensordner, Ordner, Index, indexieren, abgleichen, synchronisieren, Dokumente, Dateien, meine Dateien durchsuchen, Ordner hinzufügen, Dateitypen, kb
---

Die Wissensdatenbank ist eine Reihe von Ordnern auf diesem PC, die StarkLLM liest und durchsuchbar hält. Wenn Sie sie im Chat einschalten, können Antworten nutzen, was in diesen Dokumenten steht.

## Ordner hinzufügen und verwalten {#kb}

Öffnen Sie in der Hauptnavigation die **Wissensdatenbank**.

Oben zeigt das Feld **Ihr Wissensordner** den Ordner, den StarkLLM für Sie angelegt hat. Legen Sie Dokumente hinein: StarkLLM liest neue und geänderte Dateien von selbst. **Pfad kopieren** kopiert seinen Speicherort, und in der Desktop-App öffnet **Ordner öffnen** ihn. StarkLLM nimmt diesen Ordner beim ersten Mal von selbst in die Liste auf; wenn Sie ihn entfernt haben, fügt **Diesen Ordner hinzufügen** ihn wieder hinzu.

> **Hinweis:** Wird dieser Ordner mit einem Cloud-Dienst synchronisiert, warnt StarkLLM Sie: Dateien, die Sie dort ablegen, werden auch zu diesem Dienst hochgeladen.

So fügen Sie einen Unterordner davon als eigenen Eintrag hinzu:

1. Wählen Sie **Ordner hinzufügen**.
2. Wählen Sie den Ordner in der Liste (Doppelklick öffnet einen Ordner, **Eine Ebene höher** geht zurück) oder wählen Sie **Pfad von Hand eingeben** und tippen Sie den Pfad ein. In der Desktop-App können Sie **Ordner wählen…** verwenden.
3. Tippen Sie bei Bedarf einen **Ordnername** ein und wählen Sie dann **Ordner hinzufügen**.

Hier lassen sich nur Ordner innerhalb Ihres Wissensordners hinzufügen. Für Briefe in anderen Ordnern verwenden Sie [Briefe aus einem Ordner](help:letters-in#folder).

Öffnen Sie einen Ordner in der Liste, um seine Dokumente zu sehen. Beim Öffnen wird im Hintergrund geprüft, ob sich auf der Festplatte etwas geändert hat. Die Schaltflächen eines Ordners:

- **Jetzt abgleichen**: sucht nach hinzugefügten, geänderten und gelöschten Dateien.
- **Alle indexieren**: liest jedes Dokument, das noch wartet.
- **Ordner entfernen**: entfernt den Ordner aus der Wissensdatenbank. Die Dateien auf Ihrem Computer werden nicht gelöscht.

Jedes Dokument zeigt seinen Zustand (**Indexiert**, **Ausstehend**, **Wird indexiert** oder **Fehlgeschlagen**). **Vorschau** zeigt seinen Text, **Index** liest dieses eine Dokument erneut. Mit **Dokumente filtern…** finden Sie eine Datei, und mit **Ordner durchsuchen…** oben finden Sie einen Ordner.

## Im Chat verwenden {#use}

1. Wählen Sie im Chat über dem Eingabefeld **Wissensdatenbank**. Die Schaltfläche wechselt zu **Wissensdatenbank AN**.
2. Daneben zeigt eine zweite Schaltfläche, welche Ordner durchsucht werden, zum Beispiel **Sucht in allen Wissensordnern**. Wählen Sie sie, um die Ordner festzulegen, die dieser Arbeitsbereich verwendet, und dann **Einstellungen speichern**.

Dokumente, die Sie einem Arbeitsbereich hinzugefügt haben, gehören ohnehin zu diesem Arbeitsbereich; diese Auswahl betrifft nur die Ordner der Wissensdatenbank.

## Einstellungen der Wissensdatenbank {#settings}

Öffnen Sie **Einstellungen** > **Dokumente und Briefe** > **Wissensdatenbank**. Unter **Unterstützte Dateitypen** nennt die Seite die Formate: PDF, TXT, MD, MARKDOWN, CSV, DOCX, XLSX, EPUB, PPTX, HTML, JSON, XML, LOG, PNG, JPG, JPEG, WEBP, TIF und TIFF. Andere Formate werden nicht indexiert. Die Seite hat außerdem den Schalter **Beim Hinzufügen automatisch indexieren**; wählen Sie nach einer Änderung **Einstellungen speichern**.

Wie Dokumente durchsucht werden, stellen Sie auf einer eigenen Seite ein: siehe [Dokumentensuche](help:document-search#rag).
