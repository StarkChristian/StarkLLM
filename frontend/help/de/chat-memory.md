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
- Im Fenster der Zusammenfassung können Sie sie lesen und korrigieren, rückgängig machen oder mit **Neuen Chat mit dieser Zusammenfassung beginnen** weitermachen.

## Festhalten, was bleiben muss {#pins}

Manches muss die KI wörtlich lesen, etwa eine Vertragsklausel oder eine genaue Adresse. Wählen Sie die Nadel unter einer Nachricht: Sie bleibt dann vollständig in dem, was die KI liest – auch in einem sehr langen Chat. Im Fenster der Zusammenfassung sehen Sie die angehefteten Nachrichten, können sie lösen und ein Dokument des Arbeitsbereichs anheften: Die KI erfährt bei jeder Frage davon, und seine Stellen werden bei der Suche bevorzugt. In einem Chat lassen sich bis zu 10 Nachrichten und 5 Dokumente anheften.

## Einstellungen für Chats {#settings}

Unter **Einstellungen › Antworten und KI-Modell › Chat** legen Sie fest:

- ob lange Chats automatisch zusammengefasst werden;
- bei welchem Füllstand des Gedächtnisses (standardmäßig 75 %);
- wie viele der neuesten Runden (eine Frage mit ihrer Antwort) immer wörtlich bleiben (standardmäßig 3);
- die Kontextgröße des aktuellen Modells. StarkLLM geht nie über das hinaus, was dieser PC dafür erlaubt. Größer heißt: Die KI liest mehr auf einmal, braucht aber mehr Arbeitsspeicher und antwortet langsamer.
