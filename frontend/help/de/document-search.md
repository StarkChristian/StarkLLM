---
title: Einstellungen der Dokumentensuche
summary: Stellen Sie ein, wie StarkLLM die passenden Stellen in Ihren Dokumenten findet, und fügen Sie den optionalen Reranker für bessere Suchergebnisse hinzu.
keywords: Dokumentensuche, Sucheinstellungen, Suche, Retrieval, RAG, hybride Suche, Stichwortsuche, Suchanfrage umformulieren, Kontext verdichten, semantische Abschnitte, Reranker, Textstellen, bessere Antworten
---

Bevor StarkLLM eine Frage zu Ihren Dokumenten beantwortet, durchsucht es sie nach den passendsten Textstellen und gibt diese an das KI-Modell weiter. Auf dieser Seite stellen Sie diese Suche ein. Die Standardeinstellungen passen für die meisten Menschen.

## Sucheinstellungen {#rag}

Öffnen Sie **Einstellungen** > **Dokumente und Briefe** > **Dokumentensuche**. Alle Schalter sind eingeschaltet, bis Sie sie ändern:

- **Semantische Abschnitte**: teilt Dokumente an Bedeutungsgrenzen statt nach einer festen Zahl von Zeichen.
- **Hybride Suche (Vektor + TF-IDF)**: verbindet eine Suche nach Bedeutung mit einer Suche nach Ihren genauen Worten. Das hilft bei Namen, Zahlen und seltenen Wörtern.
- **Suchanfrage umformulieren**: Das KI-Modell schreibt einige andere Fassungen Ihrer Frage, damit auch anders formulierte Textstellen gefunden werden. Das kostet etwas zusätzliche Zeit. Solange die Websuche eingeschaltet ist, wird es nicht verwendet.
- **Kontext verdichten**: entfernt Sätze, die in den gefundenen Textstellen mehrfach vorkommen, bevor diese an das KI-Modell gehen.

Wählen Sie nach einer Änderung **Speichern**. Diese Einstellungen werden auf diesem PC gespeichert und gelten für Ihre nächsten Fragen.

Kommen die Antworten auf einem älteren PC langsam, schalten Sie **Suchanfrage umformulieren** probeweise aus. Fehlen in den Antworten Fakten, die in Ihren Dokumenten stehen, prüfen Sie, ob die **Hybride Suche** eingeschaltet ist.

## Der Reranker {#reranker}

Weiter unten auf der Seite steht **Bessere Suche mit einem Reranker (optional)**. Ein Reranker ist ein zweiter Suchschritt auf diesem PC: Ein kleines Modell, das viele Sprachen versteht, liest die besten Textstellen zusammen mit Ihrer Frage und stellt die passendsten nach vorn.

1. Wählen Sie **Herunterladen** (die Schaltfläche zeigt die Größe). Das ist nur einmal nötig und funktioniert nur, solange der [Datenschutz-Schalter](help:privacy#levels) auf Verbunden steht.
2. Ist er bereit, zeigt die Seite **Installiert und in Verwendung.** und wie lange die letzte Suche gedauert hat.

Nach dem Download arbeitet der Reranker vollständig offline, und es wird nichts über Sie oder Ihre Dokumente gesendet. Ohne ihn funktioniert die Suche genau wie bisher.

Ist der PC gerade zu langsam für den Reranker, sucht StarkLLM ohne ihn und versucht es später erneut. Lässt er sich nicht starten, zeigt die Seite das an: Wählen Sie **Entfernen** und laden Sie ihn erneut herunter. **Entfernen** löscht ihn auch, wenn Sie ihn nicht mehr möchten.

> **Hinweis:** Der Reranker wird von allen Konten auf diesem PC gemeinsam genutzt. Nur der Besitzer des PCs (ein Administratorkonto) kann ihn herunterladen oder entfernen.

Welche Ordner durchsucht werden, lesen Sie unter [Wissensdatenbank](help:knowledge-base#kb).
