---
title: Lange Chats und das Gesprächsgedächtnis
summary: Sehen, wie viel vom Gedächtnis der KI ein Chat füllt, einen langen Chat zusammenfassen und festlegen, wann StarkLLM das selbst tut.
keywords: Tokens, Kontext, Kontextgröße, Gesprächsgedächtnis, langer Chat, Zusammenfassung, zusammenfassen, komprimieren, vergessen, Anzeige, Chat-Einstellungen
---

Ein KI-Modell kann nur eine begrenzte Menge Text auf einmal lesen: seine Kontextgröße, gezählt in Tokens (etwa drei Viertel eines Wortes). Ihre Frage, die Anweisungen, die Stellen aus Ihren Dokumenten und der bisherige Chat müssen hineinpassen.

## Die Gedächtnisanzeige {#meter}

Unter dem KI-Modell in der Seitenleiste zeigt ein kleiner Balken, wie viel von der Kontextgröße des aktuellen Modells der Chat bei der letzten Antwort gefüllt hat, zum Beispiel „6.2k / 16k · 38 %“. Zeigen Sie darauf, um zu sehen, was ihn füllt: Chatverlauf, Dokumente, die Zusammenfassung des Chats und Anweisungen. Ein Klick öffnet die Zusammenfassung des Chats.

## Die Zusammenfassung eines langen Chats {#summary}

Wenn das Gedächtnis voll wird, schreibt StarkLLM für die KI eine kurze Zusammenfassung des älteren Teils: woran sie sich halten soll, Ihre Angaben, Ziele, Entscheidungen, Dokumente und offene Fragen. Ihre Nachrichten bleiben im Chat; nur was die KI liest, ändert sich. Eine Zeile im Chat zeigt, wo die Zusammenfassung endet.

- Wählen Sie unter einer Antwort **Alles bis hierher zusammenfassen**, um es selbst zu tun.
- Im Fenster der Zusammenfassung können Sie sie lesen und korrigieren, mit **Zusammenfassung rückgängig machen** zurücknehmen oder **Neuen Chat mit dieser Zusammenfassung beginnen** wählen.

StarkLLM vergleicht die Zahlen und Daten der Zusammenfassung mit Ihren Nachrichten. „(?)“ hinter einer Zahl heißt, dass sie dort nicht gefunden wurde: Bitte prüfen Sie sie. Sah eine Nachricht im Chat nach Betrug aus, hält die Zusammenfassung das unter **Warnungen** fest. Trotzdem kann in einer Zusammenfassung etwas fehlen; heften Sie deshalb an, was wichtig ist.

Arbeiten Sie in einem langen Chat an einer Rede oder einem Brief? Schreiben Sie: „Zeig mir die ganze Rede, wie sie jetzt ist“. StarkLLM zeigt dann die neueste Fassung Wort für Wort, wie sie im Chat steht; die KI schreibt sie nicht neu. Änderungen, um die Sie gebeten haben und die noch fehlen, stehen darunter. Das geht, wenn der Chat mindestens zwei Fassungen des Textes enthält, der Arbeitsbereich keine Dokumente hat und Sie nichts anderes dazu fragen. Sonst antwortet die KI, und der Wortlaut kann abweichen: Vergleichen Sie ihn mit der früheren Fassung.

## Festhalten, was bleiben muss {#pins}

Manches muss die KI wörtlich lesen, etwa eine Vertragsklausel oder eine genaue Adresse. Wählen Sie die Nadel unter einer Nachricht: Sie bleibt dann vollständig in dem, was die KI liest – auch in einem sehr langen Chat. Im Fenster der Zusammenfassung sehen Sie die angehefteten Nachrichten, können sie lösen und ein Dokument des Arbeitsbereichs anheften: Die KI erfährt bei jeder Frage davon, und seine Stellen werden bei der Suche bevorzugt. In einem Chat lassen sich bis zu 10 Nachrichten und 5 Dokumente anheften.

## Einstellungen für Chats {#settings}

Öffnen Sie **Einstellungen** > **Antworten und KI-Modell**. Dort legen Sie mit **Lange Chats automatisch zusammenfassen** fest, ob StarkLLM das selbst tut. Alles Weitere steht im Teil **Für Fachleute**:

- **Wann ein langer Chat zusammengefasst wird**: wie voll das Gedächtnis dafür sein muss (standardmäßig 75 %).
- **Neueste Fragen, die wörtlich bleiben**: So viele Fragen mit ihren Antworten werden nie zusammengefasst (standardmäßig 3).
- **Wie viel die KI auf einmal liest**: die Kontextgröße des aktuellen Modells. StarkLLM geht nie über das hinaus, was dieser Computer dafür erlaubt. Größer heißt: Die KI liest mehr auf einmal, braucht aber mehr Arbeitsspeicher und antwortet langsamer.
