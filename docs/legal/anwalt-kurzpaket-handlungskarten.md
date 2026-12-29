# Handlungskarten in StarkLLM – Kurzpaket für die anwaltliche Durchsicht

Stand: 26.12.2026 · Code: Branch `feat/action-card-letter-corpus` (lokal, auf Basis von `main`) · Alle Beispiele und
Namen in den Tests sind erfunden.

## 1. Worum es geht

StarkLLM ist eine App, die auf dem eigenen PC läuft und Briefe liest. Die **Handlungskarten** erscheinen bei einem
amtlichen Brief, wenn er zu einer von wenigen festen Situationen passt (Liste in Abschnitt 4 und 4a). Eine Karte zeigt:

- was man in dieser Situation üblicherweise tut,
- bis wann (vom Programm nach festen Regeln gerechnet, nie vom KI-Modell),
- die Rechtsgrundlage mit Link, die offizielle Stelle und eine Beratungsstelle,
- bei drei Karten einen deutschen Briefentwurf zum Kopieren.

Die Nutzerin oder der Nutzer bestätigt die Daten selbst (z. B. den Tag, an dem ein Brief oder eine Ware ankam) und
sendet alles selbst. Die App sendet, zahlt und unterschreibt nichts. Die Funktion ist **standardmäßig ausgeschaltet**.

## 2. Entscheidung des Inhabers und Stand

- **Neu (25.12.2026):** Die Karten werden jetzt durch einen KI-Agenten gegen den amtlichen Text geprüft. **Vor jeder
  „stabilen“ Veröffentlichung prüft eine Anwältin oder ein Anwalt.** Bis dahin bleiben die Karten in stabilen
  Versionen aus. Grund: Wenn die Karten als Rechtsdienstleistung gelten, verlangt § 6 Abs. 2 RDG auch für unentgeltliche
  Hilfe die Anleitung durch eine juristisch qualifizierte Person.
- Das ersetzt die Entscheidung vom 24.12.2026 („nur Agentenprüfung“). Das ausführliche Prüfpaket vom 24.12.2026
  (`docs/legal/lawyer-review-948.md`, jede Aussage mit Quelle und Bewertung) bleibt als Anhang gültig.
- Agentenprüfungen: 24.12.2026 (83 Punkte, 13 Stellen geändert) und 25.12.2026 (Abschnitt 6).

**Unsere Bitte:** Prüfen Sie die Texte der Karten (Abschnitt 4), die Hinweise (Abschnitt 3), die Entwürfe
(Abschnitt 5) und beantworten Sie die Fragen in Abschnitt 8. Eine kurze Antwort je Karte genügt: „in Ordnung“,
„ändern in …“ oder „streichen“.

## 3. Was die App zu jeder Karte sagt (Wortlaut, deutsch)

Diese Sätze stehen bei den Karten. Alle gibt es in 11 Sprachen; maßgeblich für Sie ist Deutsch.

| Wo | Wortlaut |
|---|---|
| Hinweis bei allen Karten | „Allgemeine Information, keine Rechtsberatung. StarkLLM prüft nicht, ob Ihr Fall richtig ist. Prüfen Sie die Daten in Ihrem Brief.“ |
| Überschrift | „Was Sie tun können“ |
| Frist | „Erledigen bis“ + Datum; bei der Verweis-Karte Kündigungsschutzklage stattdessen „Letzter Tag für eine Klage (falls Sie klagen wollen)“ + Datum |
| Wochenende/Feiertag (nur Widerruf, Arbeitsuchendmeldung innerhalb von 3 Tagen, Kündigungsschutzklage) | „Nach dem Gesetz verschiebt sich der letzte Tag auf den {Datum} (Wochenende oder Feiertag). Sicherer ist der frühere Tag.“ |
| Früher Beginn (nur Aufenthaltstitel) | „Tipp: Beginnen Sie ab dem {Datum}. Ämter brauchen oft Zeit.“ (bis 25.12.2026: „Unser Rat: …“; geändert, weil das nach Rat im Einzelfall klang) |
| Tag vorbei | „Dieser Tag ist schon vorbei. Prüfen Sie das Datum und fragen Sie eine Beratungsstelle, was Sie noch tun können.“ |
| Letzter Tag | „Heute ist der letzte Tag. Handeln Sie heute.“ Bei der Verweis-Karte: „Heute ist der letzte Tag für eine Klage.“ |
| Datum fehlt | „Der Brief nennt das nötige Datum nicht. Bitte eingeben:“ |
| Eingangstag | „Gezählt ab dem Datum des Briefs. Kam er später an, geben Sie diesen Tag ein:“ |
| Widerruf: Tage | „… Bei Waren beginnen die 14 Tage an dem Tag, an dem sie ankamen (eine Bestellung in mehreren Paketen: das letzte; regelmäßige Lieferungen wie ein Abo: die erste). Bei Dienstleistungen an dem Tag, an dem der Vertrag geschlossen wurde. Geben Sie den passenden Tag ein:“ Ohne Eingabe: „14 Tage, ab dem Briefdatum gezählt. Wurde der Vertrag früher geschlossen (Dienstleistungen) oder kam die Ware früher an, ist der Tag früher: Geben Sie diesen Tag unten ein.“ |
| Verweis-Karten (Kündigung durch Arbeitgeber oder Vermieter) | „Hier braucht es eine rechtliche Einschätzung. StarkLLM kann Ihren Fall nicht beurteilen: Fragen Sie eine Beratungsstelle oder einen Anwalt.“ |
| Karte vom KI-Modell gewählt | „Das KI-Modell meint, dass es in diesem Brief darum geht. Bitte prüfen.“ |
| Briefentwurf | „Automatisch von StarkLLM geschrieben, einer KI-App. Prüfen Sie jede Zeile und füllen Sie die [Klammern] aus, bevor Sie ihn selbst senden.“ Der kopierte Text endet zusätzlich mit „Mit KI-Unterstützung erstellt (StarkLLM)“ (PR #1026). |

## 4. Die zwölf Karten und ein Hinweis

Wortlaut aus den Kartendateien (`backend/app/services/action_cards/cards/*.json`). „Frist im Programm“ beschreibt, wie
der Code rechnet. Grundsatz: Ist ein Datum unsicher, nimmt das Programm den **früheren** Tag oder fragt nach.

### K1. Aufenthaltstitel verlängern

`de.aufenthg.renewal` · nur Anleitung · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Stellen Sie den Antrag bei Ihrer Ausländerbehörde, bevor der Titel abläuft. Buchen Sie früh einen Termin und bewahren Sie einen Nachweis über den Antrag auf.
- **Warum (Text der Karte):** Wer rechtzeitig beantragt, dessen Titel gilt bis zur Entscheidung weiter (Fiktion). Dafür gibt die Behörde eine Fiktionsbescheinigung. Das gilt nicht für ein Schengen-Visum. Wenn Sie zu spät sind, fragen Sie eine Beratungsstelle.
- **Frist im Programm:** Antrag vor Ablauf des Titels (§ 81 Abs. 4 AufenthG). Die Karte nennt den Tag vor dem Ablaufdatum; am Ablauftag selbst: „Heute ist der letzte Tag“. Tipp: 3 Monate vorher beginnen. Ablaufdatum nur aus Sätzen mit eindeutigem Titelwort, sonst fragt die Karte.
- **Rechtsgrundlagen:** [§ 81 Abs. 4, 5 AufenthG](https://www.gesetze-im-internet.de/aufenthg_2004/__81.html)
- **Beratung:** [mbeon (Migrationsberatung online)](https://www.mbeon.de)

### K2. Vertrag kündigen

`de.bgb.contract_cancel` · Handlungskarte · geprüft am 2026-12-26 · mit Briefentwurf

- **Was tun (Text der Karte):** Sehen Sie in Ihrem Vertrag nach der Kündigungsfrist. Online geschlossene Verträge brauchen auf der Webseite einen Button „Verträge hier kündigen“. Oder senden Sie den Entwurf unten. Heben Sie die Bestätigung auf.
- **Warum (Text der Karte):** Bei vielen Verträgen, die seit dem 1. März 2022 geschlossen wurden und sich von selbst verlängert haben, darf die Kündigungsfrist höchstens einen Monat betragen. Eine Kündigung über den Button muss das Unternehmen bestätigen. Den genauen Tag nennt Ihr Vertrag.
- **Frist im Programm:** Kein Tag wird gerechnet.
- **Rechtsgrundlagen:** [§ 309 Nr. 9 BGB](https://www.gesetze-im-internet.de/bgb/__309.html); [§ 312k BGB](https://www.gesetze-im-internet.de/bgb/__312k.html)
- **Beratung:** [Verbraucherzentrale](https://www.verbraucherzentrale.de/beratung)

### K3. Widerruf eines Online- oder Telefonvertrags

`de.bgb.withdrawal` · Handlungskarte · geprüft am 2026-12-26 · mit Briefentwurf

- **Was tun (Text der Karte):** Wenn Sie widerrufen möchten: Erklären Sie das klar, zum Beispiel mit dem Entwurf unten. Ein Grund ist nicht nötig. Es genügt, den Widerruf rechtzeitig abzusenden. Bewahren Sie einen Nachweis über das Absenden auf.
- **Warum (Text der Karte):** Bei Waren beginnen die 14 Tage, wenn sie ankommen. Bei Strom, Gas, Wasser, Fernwärme und Downloads beginnen sie mit dem Tag des Vertragsschlusses. Bei Dienstleistungen kann das Recht früher enden: Lesen Sie die Widerrufsbelehrung, die Sie bekommen haben. Bei Dienstleistungen beginnen die 14 Tage mit dem Tag des Vertragsschlusses; lag er vor dem Datum dieses Briefs, zählen Sie ab diesem Tag. Nicht jeder Vertrag kann widerrufen werden, zum Beispiel bei Waren nach Maß, geöffneten versiegelten Hygieneartikeln oder Tickets für einen festen Termin. Ihre Widerrufsbelehrung sagt, ob Sie widerrufen können.
- **Frist im Programm:** 14 Tage. Start: Briefdatum; oder der eingegebene Tag, an dem die Ware ankam (§ 356 Abs. 2 Nr. 1 BGB), oder der eingegebene Tag des Vertragsschlusses (Dienstleistungen, § 355 Abs. 2 S. 2 BGB); sind beide eingegeben, zählt der frühere. Ein vom KI-Modell gelesenes Datum wird dafür nie verwendet. Wochenende/Feiertag: verschobener Tag nach § 193 BGB wird zusätzlich gezeigt, die Karte rät zum früheren.
- **Rechtsgrundlagen:** [§ 355 Abs. 1, 2 BGB](https://www.gesetze-im-internet.de/bgb/__355.html); [§ 356 Abs. 2 BGB](https://www.gesetze-im-internet.de/bgb/__356.html); [§ 312g Abs. 2 BGB](https://www.gesetze-im-internet.de/bgb/__312g.html); [§ 193 BGB](https://www.gesetze-im-internet.de/bgb/__193.html)
- **Beratung:** [Verbraucherzentrale](https://www.verbraucherzentrale.de/beratung)

### K4. Wohnsitz anmelden

`de.bmg.registration` · Handlungskarte · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Melden Sie sich beim Bürgeramt Ihrer neuen Gemeinde an. Nehmen Sie Ausweis oder Pass und diese Wohnungsgeberbestätigung mit. Manche Orte bieten das online an.
- **Warum (Text der Karte):** Das Gesetz gibt dafür zwei Wochen nach dem Einzug. Wer ins Ausland zieht und keine neue Wohnung in Deutschland hat, muss sich innerhalb von zwei Wochen abmelden.
- **Frist im Programm:** Innerhalb von 2 Wochen nach dem Einzug (§ 17 Abs. 1 BMG). Einzugstag: der früheste Tag in einem Satz mit „Einzug/bezogen“.
- **Rechtsgrundlagen:** [§ 17 Abs. 1, 2 BMG](https://www.gesetze-im-internet.de/bmg/__17.html)

### K5. Kindergeld beantragen

`de.estg.child_benefit` · Handlungskarte · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Stellen Sie den Antrag bei der Familienkasse, online oder auf Papier mit Ihrer Unterschrift. Spätere Änderungen müssen Sie sofort melden.
- **Warum (Text der Karte):** Kindergeld gibt es ab dem Monat der Geburt, rückwirkend aber höchstens für sechs Monate vor dem Monat, in dem der Antrag eingeht.
- **Frist im Programm:** Geburtsdatum: der früheste Tag in einem Satz mit „geboren/Geburtsdatum“ (nie das Ausstellungsdatum einer Urkunde). Rückwirkend nur 6 Monate vor dem Antragsmonat (§ 66 Abs. 2, § 70 Abs. 1 S. 2 EStG): die Karte nennt den letzten Tag, an dem jeder Monat ab Geburt noch gezahlt wird.
- **Rechtsgrundlagen:** [§ 66 Abs. 2 EStG](https://www.gesetze-im-internet.de/estg/__66.html); [§ 67 EStG](https://www.gesetze-im-internet.de/estg/__67.html); [§ 70 Abs. 1 Satz 2 EStG](https://www.gesetze-im-internet.de/estg/__70.html)
- **Offizielle Seite:** [Familienkasse](https://www.arbeitsagentur.de/familie-und-kinder/kindergeld)

### K6. Geld zurück bei Zugverspätung (Fahrgastrechte)

`de.eu.rail_compensation` · Handlungskarte · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Verlangen Sie die Entschädigung mit dem Fahrgastrechte-Formular oder im DB-Konto. Heben Sie Fahrkarte und Nachweis der Verspätung auf.
- **Warum (Text der Karte):** Mindestens 25 % des Fahrpreises bei 60 bis 119 Minuten Verspätung, 50 % ab 120 Minuten. Die Bahn zahlt innerhalb eines Monats und darf Beträge unter 4 Euro ablehnen. Nicht bei einer Verspätung, die Sie vor dem Kauf kannten. Nicht, wenn die Bahn zeigt, dass außergewöhnliche Umstände wie ein Unwetter die Verspätung verursacht haben; Streiks des eigenen Personals der Bahn zählen trotzdem. Für Zeitkarten gelten eigene Regeln.
- **Frist im Programm:** Kein Tag wird gerechnet.
- **Rechtsgrundlagen:** [Art. 19 VO (EU) 2021/782](https://eur-lex.europa.eu/eli/reg/2021/782/oj)
- **Offizielle Seite:** [Deutsche Bahn: Fahrgastrechte](https://www.bahn.de/service/informationen-buchung/fahrgastrechte)

### K7. Befreiung vom Rundfunkbeitrag beantragen

`de.rundfunk.exemption` · Handlungskarte · geprüft am 2026-12-26 · mit Briefentwurf

- **Was tun (Text der Karte):** Wer bestimmte Leistungen bekommt (zum Beispiel Grundsicherungsgeld, Sozialhilfe oder BAföG), kann die Befreiung vom Rundfunkbeitrag beantragen. Prüfen Sie auf rundfunkbeitrag.de, ob Ihre Leistung auf der Liste steht. Die Befreiung kommt nicht automatisch: Füllen Sie das Formular auf rundfunkbeitrag.de aus, drucken Sie es aus, unterschreiben Sie es und senden Sie es mit einer Kopie des Bescheids. Bei BAföG oder anderer Ausbildungsförderung nur, wenn Sie nicht bei Ihren Eltern wohnen.
- **Warum (Text der Karte):** Die Befreiung beginnt mit dem Beginn Ihrer Leistung. Frühere Zeit zählt höchstens 3 Jahre ab dem Antrag zurück.
- **Frist im Programm:** Kein Tag wird gerechnet.
- **Rechtsgrundlagen:** [rundfunkbeitrag.de: Empfänger von Sozialleistungen](https://www.rundfunkbeitrag.de/buergerinnen-und-buerger/informationen/empfaenger-von-sozialleistungen)
- **Offizielle Seite:** [ARD ZDF Deutschlandradio Beitragsservice](https://www.rundfunkbeitrag.de/buergerinnen_und_buerger/formulare/befreiung_oder_ermaessigung_beantragen/index_ger.html)

### K8. Grundsicherungsgeld (früher Bürgergeld) weiter beantragen (Weiterbewilligungsantrag)

`de.sgb2.renewal` · Handlungskarte · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Stellen Sie den Antrag für den nächsten Zeitraum bei Ihrem Jobcenter: online, schriftlich, persönlich oder telefonisch.
- **Warum (Text der Karte):** Grundsicherungsgeld gibt es nur auf Antrag und nicht für die Zeit davor. Der Bewilligungszeitraum beträgt meist ein Jahr, in manchen Fällen sechs Monate. Ein Antrag wirkt auf den Ersten des Monats zurück, in dem Sie ihn stellen.
- **Frist im Programm:** Weiterbewilligungsantrag bis zum letzten Tag des Bewilligungszeitraums (§ 37, § 41 Abs. 3 SGB II).
- **Rechtsgrundlagen:** [§ 37 Abs. 1, 2 SGB II](https://www.gesetze-im-internet.de/sgb_2/__37.html); [§ 41 Abs. 3 SGB II](https://www.gesetze-im-internet.de/sgb_2/__41.html)
- **Offizielle Seite:** [Bundesagentur für Arbeit: Weiterbewilligungsantrag](https://www.arbeitsagentur.de/grundsicherung/weiterbewilligungsantrag)

### K9. Arbeitsuchend melden

`de.sgb3.job_seeking` · Handlungskarte · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Melden Sie der Agentur für Arbeit, dass Ihre Arbeit endet: online, per Telefon 0800 4 555500 oder vor Ort. Nutzen Sie nur einen Weg.
- **Warum (Text der Karte):** Wer sich zu spät meldet, kann eine Woche Arbeitslosengeld verlieren (Sperrzeit). Das gilt auch, wenn Sie gegen das Ende der Arbeit klagen.
- **Frist im Programm:** Spätestens 3 Monate vor dem Ende der Arbeit (§ 38 Abs. 1 SGB III). Erfährt man es später: innerhalb von 3 Tagen ab Kenntnis; gezählt ab Briefdatum oder dem eingegebenen Tag des Eingangs. Fällt der letzte der 3 Tage auf Wochenende/Feiertag, zeigt die Karte zusätzlich den verschobenen Tag (§ 26 Abs. 3 SGB X), rät aber zum früheren. Bei den 3 Monaten (rückwärts gerechnet) zeigt sie keinen späteren Tag; sie sagt an einem solchen verschobenen Tag aber „Heute ist der letzte Tag“, nicht „vorbei“.
- **Rechtsgrundlagen:** [§ 38 Abs. 1 SGB III](https://www.gesetze-im-internet.de/sgb_3/__38.html); [§ 159 Abs. 1 Satz 2 Nr. 9, Abs. 6 SGB III](https://www.gesetze-im-internet.de/sgb_3/__159.html)
- **Offizielle Seite:** [Bundesagentur für Arbeit](https://www.arbeitsagentur.de/arbeitslos-arbeit-finden/arbeitslosengeld/ihre-schritte-wenn-sie-arbeitslos-werden/wie-sie-sich-arbeitsuchend-melden)

### K10. Arbeitslos melden

`de.sgb3.unemployment` · Handlungskarte · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Melden Sie sich bei der Agentur für Arbeit arbeitslos, vor Ort oder online. Online brauchen Sie den Ausweis mit Online-Funktion (eID). Damit gilt auch das Arbeitslosengeld als beantragt. Die Agentur bittet Sie danach, den Antrag auf Arbeitslosengeld als eigenen Schritt auszufüllen. Tun Sie das bald, damit sich das Geld nicht verzögert.
- **Warum (Text der Karte):** Arbeitslosengeld gibt es erst ab der Arbeitslosmeldung. Das ist ein zweiter Schritt: Die Arbeitsuchendmeldung reicht dafür nicht.
- **Frist im Programm:** Spätestens am ersten Tag ohne Arbeit; frühestens 3 Monate vorher (§§ 137, 141 SGB III).
- **Rechtsgrundlagen:** [§ 137 Abs. 1 SGB III](https://www.gesetze-im-internet.de/sgb_3/__137.html); [§ 141 SGB III](https://www.gesetze-im-internet.de/sgb_3/__141.html); [§ 323 Abs. 1 Satz 2 SGB III](https://www.gesetze-im-internet.de/sgb_3/__323.html)
- **Offizielle Seite:** [Bundesagentur für Arbeit](https://www.arbeitsagentur.de/arbeitslos-melden)

### K11. Wenn Sie die Kündigung für falsch halten (Kündigungsschutzklage)

`refer.de.dismissal` · nur Verweis auf Beratung · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Holen Sie schnell Rat: bei einer Gewerkschaft, einem Fachanwalt für Arbeitsrecht oder der Rechtsantragsstelle des Arbeitsgerichts.
- **Warum (Text der Karte):** Eine Klage beim Arbeitsgericht muss innerhalb von 3 Wochen nach Eingang der schriftlichen Kündigung erhoben werden. StarkLLM beurteilt nicht, ob die Kündigung richtig ist.
- **Frist im Programm:** Die Karte zeigt den Tag für die Klage: 3 Wochen nach Zugang (§ 4 KSchG), ab Briefdatum oder eingegebenem Eingangstag; Wochenende/Feiertag: verschobener Tag zusätzlich (§ 222 Abs. 2 ZPO, § 193 BGB), die Karte rät zum früheren.
- **Rechtsgrundlagen:** [§ 4 Satz 1 KSchG](https://www.gesetze-im-internet.de/kschg/__4.html)
- **Beratung:** Rechtsantragsstelle des Arbeitsgerichts; Gewerkschaft; Fachanwalt für Arbeitsrecht

### K12. Ihr Vermieter kündigt die Wohnung

`refer.de.tenancy` · nur Verweis auf Beratung · geprüft am 2026-12-26

- **Was tun (Text der Karte):** Holen Sie bald Rat bei einem Mieterverein oder einem Anwalt. Unterschreiben Sie vorher nichts.
- **Warum (Text der Karte):** Ob die Kündigung wirksam ist und welche Fristen gelten, hängt von Ihrem Fall ab. StarkLLM kann das nicht beurteilen.
- **Frist im Programm:** Kein Tag wird gerechnet.
- **Rechtsgrundlagen:** [§ 568 BGB](https://www.gesetze-im-internet.de/bgb/__568.html)
- **Beratung:** [Deutscher Mieterbund / Mieterverein](https://www.mieterbund.de); [Verbraucherzentrale](https://www.verbraucherzentrale.de/beratung); Fachanwalt für Miet- und Wohnungseigentumsrecht

### K13. Hinweis statt Karte: Laut Brief kein Widerrufsrecht

`note.de.no_withdrawal` · nur Hinweis, ohne Frist und ohne Entwurf · geprüft am 2026-12-26

- **Wann:** statt der Widerrufskarte (K3), wenn ein Satz des Briefs klar sagt, dass für diesen Vertrag kein Widerrufsrecht besteht (z. B. „Bei diesem Artikel besteht kein Widerrufsrecht“, „Ihr Widerrufsrecht ist ausgeschlossen“). Nicht bei der allgemeinen Liste der Ausnahmen in einer Widerrufsbelehrung („besteht nicht bei Verträgen …“, „erlischt vorzeitig, wenn …“), nicht bei „nicht ausgeschlossen“ und nicht bei Regeln für andere Waren; dann bleibt die Widerrufskarte.
- **Text:** Der Brief sagt, dass hier kein Widerrufsrecht besteht. Sie können das in der Widerrufsbelehrung oder den AGB prüfen oder bei einer Verbraucherzentrale nachfragen.
- **Darunter:** Bei manchen Verträgen gibt es nach dem Gesetz kein Widerrufsrecht (§ 312g Abs. 2 BGB). StarkLLM beurteilt nicht, ob das für Ihren Vertrag gilt.
- **Rechtsgrundlagen:** [§ 312g Abs. 2 BGB](https://www.gesetze-im-internet.de/bgb/__312g.html)
- **Beratung:** [Verbraucherzentrale](https://www.verbraucherzentrale.de/beratung)

## 4a. Drei neue Karten (26.12.2026; Agentenprüfung: Fristen richtig, Geltungsbereich danach eingeengt)

Für die Briefe, die Menschen am häufigsten bekommen. Alle drei sind „nur Anleitung“ ohne Briefentwurf; der Tag hat
einen eigenen, neutralen Namen statt „Erledigen bis“. Wie die anderen Karten: allgemeine Information, keine
Rechtsberatung; standardmäßig aus.

### K14. Wenn Sie einen Steuerbescheid für falsch halten (Einspruch)

`de.ao.objection` · nur Anleitung · geprüft am 2026-12-26

- **Wann:** Finanzamt oder Familienkasse, Bescheid mit Einspruch (nicht: Einspruchsentscheidung)
- **Was tun (Text der Karte):** Ein Einspruch ist innerhalb eines Monats möglich: schriftlich an das Finanzamt oder die Familienkasse aus dem Bescheid, elektronisch (beim Finanzamt zum Beispiel über Mein ELSTER) oder dort persönlich zur Niederschrift. Nennen Sie den Bescheid (Steuerart, Jahr, Datum). Eine Begründung ist nicht zwingend, soll aber angegeben werden. Lesen Sie die Rechtsbehelfsbelehrung am Ende des Bescheids.
- **Warum (Text der Karte):** Die Frist beginnt mit der Bekanntgabe: bei einem Brief mit der Post am vierten Tag nach der Aufgabe zur Post. Der Betrag bleibt während des Einspruchs fällig, außer das Amt setzt die Zahlung auf Antrag aus (Aussetzung der Vollziehung). StarkLLM beurteilt nicht, ob der Bescheid richtig ist.
- **Name des Tages:** „Letzter Tag für einen Einspruch (falls Sie Einspruch einlegen wollen)“; am letzten Tag „Heute ist der letzte Tag für einen Einspruch.“
- **Frist im Programm:** Ein Monat, gezählt ab dem Datum des Briefs. Nach dem Gesetz beginnt die Frist etwas später (ein Brief mit der Post gilt am vierten Tag nach der Aufgabe zur Post als bekannt gegeben), dieser Tag ist also der frühere. Wochenende/Feiertag: verschobener Tag zusätzlich, die Karte rät zum früheren.
- **Rechtsgrundlagen:** [§ 355 Abs. 1 AO](https://www.gesetze-im-internet.de/ao_1977/__355.html); [§ 122 Abs. 2 AO](https://www.gesetze-im-internet.de/ao_1977/__122.html); [§ 357 AO](https://www.gesetze-im-internet.de/ao_1977/__357.html); [§ 361 AO](https://www.gesetze-im-internet.de/ao_1977/__361.html); [§ 108 Abs. 3 AO](https://www.gesetze-im-internet.de/ao_1977/__108.html)
- **Offizielle Seite:** [ELSTER](https://www.elster.de)
- **Beratung:** Lohnsteuerhilfeverein; Steuerberaterin oder Steuerberater

### K15. Wenn Sie einen Bescheid vom Jobcenter, von der Kranken- oder Pflegekasse oder der Rentenversicherung für falsch halten (Widerspruch)

`de.sgg.objection` · nur Anleitung · geprüft am 2026-12-26

- **Wann:** Jobcenter, Agentur für Arbeit, Kranken- oder Pflegekasse, Rentenversicherung, Sozialamt, Elterngeldstelle: Bescheid mit Widerspruch (nicht: Widerspruchsbescheid; nicht bei Wohngeld, BAföG, Unterhaltsvorschuss)
- **Was tun (Text der Karte):** Ein Widerspruch ist innerhalb eines Monats möglich: schriftlich an die Stelle, die den Bescheid erlassen hat, elektronisch, wo sie das anbietet, oder dort persönlich zur Niederschrift. Nennen Sie den Bescheid (Datum, Aktenzeichen). Das Gesetz verlangt keine Begründung. Lesen Sie die Rechtsbehelfsbelehrung am Ende des Bescheids. Das gilt für Bescheide vom Jobcenter, von der Agentur für Arbeit, einer Kranken- oder Pflegekasse, der Rentenversicherung, dem Sozialamt oder der Elterngeldstelle. Bei anderen Stellen (zum Beispiel für BAföG oder Wohngeld) können andere Regeln gelten: Maßgeblich ist die Rechtsbehelfsbelehrung im Bescheid.
- **Warum (Text der Karte):** Die Frist beginnt mit der Bekanntgabe: bei einem Brief mit der Post am vierten Tag nach der Aufgabe zur Post. Oft wird der Bescheid bis zur Entscheidung über den Widerspruch nicht umgesetzt (aufschiebende Wirkung), aber nicht immer: zum Beispiel nicht, wenn das Jobcenter eine Leistung aufhebt, zurücknimmt oder mindert. StarkLLM beurteilt nicht, ob der Bescheid richtig ist.
- **Name des Tages:** „Letzter Tag für einen Widerspruch (falls Sie widersprechen wollen)“; am letzten Tag „Heute ist der letzte Tag für einen Widerspruch.“
- **Frist im Programm:** Ein Monat, gezählt ab dem Datum des Briefs. Nach dem Gesetz beginnt die Frist etwas später (ein Brief mit der Post gilt am vierten Tag nach der Aufgabe zur Post als bekannt gegeben), dieser Tag ist also der frühere. Wochenende/Feiertag: verschobener Tag zusätzlich, die Karte rät zum früheren.
- **Rechtsgrundlagen:** [§ 84 Abs. 1 SGG](https://www.gesetze-im-internet.de/sgg/__84.html); [§ 37 Abs. 2 SGB X](https://www.gesetze-im-internet.de/sgb_10/__37.html); [§ 64 Abs. 3 SGG](https://www.gesetze-im-internet.de/sgg/__64.html); [§ 86a SGG](https://www.gesetze-im-internet.de/sgg/__86a.html); [§ 39 SGB II](https://www.gesetze-im-internet.de/sgb_2/__39.html)
- **Beratung:** Sozialverband VdK; Sozialverband Deutschland (SoVD); Fachanwalt für Sozialrecht

### K16. Ihr Vermieter bittet um Zustimmung zu einer Mieterhöhung

`de.bgb.rent_increase` · nur Anleitung · geprüft am 2026-12-26

- **Wann:** Mieterhöhung mit Bitte um Zustimmung (nicht: Modernisierung/§ 559, Staffel- oder Indexmiete, geförderter Wohnraum)
- **Was tun (Text der Karte):** Sie müssen nicht sofort zustimmen: Sie haben Zeit bis zum Ende des zweiten Kalendermonats nach Eingang des Schreibens. Prüfen Sie die Begründung im Schreiben (zum Beispiel den Mietspiegel). Ob die Erhöhung zulässig ist, kann ein Mieterverein prüfen. Diese Karte gilt für die Bitte um Zustimmung zur ortsüblichen Vergleichsmiete (§ 558 BGB). Eine Erhöhung nach Modernisierung braucht keine Zustimmung; für Staffel- und Indexmiete und für geförderten Wohnraum gelten eigene Regeln.
- **Warum (Text der Karte):** Stimmen Sie zu, schulden Sie die höhere Miete ab Beginn des dritten Kalendermonats nach Eingang des Schreibens. Stimmen Sie nicht rechtzeitig zu, kann der Vermieter auf Zustimmung klagen. Die Miete muss bei Beginn der Erhöhung seit 15 Monaten unverändert sein und darf in 3 Jahren um höchstens 20 % steigen (in manchen Gebieten 15 %). Nach einem solchen Schreiben können Sie außerdem bis zum Ende des zweiten Monats nach Eingang zum Ende des übernächsten Monats kündigen; die Erhöhung tritt dann nicht ein. StarkLLM beurteilt nicht, ob die Erhöhung zulässig ist.
- **Name des Tages:** „Bedenkzeit bis“; am letzten Tag „Heute ist der letzte Tag der Bedenkzeit.“
- **Frist im Programm:** Bis zum Ende des zweiten Kalendermonats nach Eingang des Schreibens (gezählt ab dem Datum des Schreibens). Wochenende/Feiertag: verschobener Tag zusätzlich, die Karte rät zum früheren.
- **Rechtsgrundlagen:** [§ 558 BGB](https://www.gesetze-im-internet.de/bgb/__558.html); [§ 558a BGB](https://www.gesetze-im-internet.de/bgb/__558a.html); [§ 558b BGB](https://www.gesetze-im-internet.de/bgb/__558b.html); [§ 561 BGB](https://www.gesetze-im-internet.de/bgb/__561.html)
- **Beratung:** Deutscher Mieterbund / Mieterverein; Verbraucherzentrale; Fachanwalt für Miet- und Wohnungseigentumsrecht

## 5. Die drei Briefentwürfe (Wortlaut, ohne eingesetzte Daten)

**Widerruf**

```text
[Ihr Name]
[Straße und Hausnummer]
[PLZ Ort]

[Empfänger und Anschrift]

[Ort], 25.12.2026

Widerruf

Sehr geehrte Damen und Herren,

hiermit widerrufe ich den von mir abgeschlossenen Vertrag über [Ware oder Dienstleistung].

Bestellt am: [Datum]  /  Erhalten am: [Datum]

Bitte bestätigen Sie mir den Eingang dieses Widerrufs und erstatten Sie mir die gezahlten Beträge.

Mit freundlichen Grüßen


[Ihr Name]
```

**Kündigung eines Vertrags**

```text
[Ihr Name]
[Straße und Hausnummer]
[PLZ Ort]

[Empfänger und Anschrift]

[Ort], 25.12.2026

Kündigung

Sehr geehrte Damen und Herren,

hiermit kündige ich den oben genannten Vertrag zum nächstmöglichen Zeitpunkt.

Bitte bestätigen Sie mir die Kündigung schriftlich und nennen Sie mir den Tag, an dem der Vertrag endet.

Mit freundlichen Grüßen


[Ihr Name]
```

**Befreiung Rundfunkbeitrag**

```text
[Ihr Name]
[Straße und Hausnummer]
[PLZ Ort]

ARD ZDF Deutschlandradio Beitragsservice
[Anschrift: siehe rundfunkbeitrag.de]

[Ort], 25.12.2026

Antrag auf Befreiung von der Rundfunkbeitragspflicht

Sehr geehrte Damen und Herren,

anbei sende ich Ihnen meinen ausgefüllten und unterschriebenen Antrag auf Befreiung von der Rundfunkbeitragspflicht (Formular von rundfunkbeitrag.de).

Ich erhalte [Name der Leistung, z. B. Grundsicherungsgeld] seit dem [Datum]. Den Bescheid lege ich als Kopie bei.

Meine Beitragsnummer: [Beitragsnummer, falls vorhanden]

Anlagen: Antragsformular (unterschrieben), Kopie des Bescheids

Mit freundlichen Grüßen


[Ihr Name]
```

## 6. Ergebnis der Agentenprüfung

Ein unabhängiger KI-Agent hat am 25.12.2026 jede Aussage der Karten und des Codes gegen die amtlichen Texte geprüft
(gesetze-im-internet.de, arbeitsagentur.de, rundfunkbeitrag.de, EUR-Lex). Er kannte unsere Bewertung nicht.

**Ergebnis: 86 Punkte – 71 in Ordnung, 2 falsch, 11 irreführend, 2 nicht geprüft.**

**Behoben (Tage, die später als nach dem Gesetz sein konnten):**

| Punkt | Befund | Änderung |
|---|---|---|
| K6 (falsch) | „Geburtsurkunde, ausgestellt am …“ konnte als Geburtsdatum gelesen werden; Kindergeld-Tag dann zu spät. | „Geburtsurkunde“ zählt nicht mehr als Geburtswort; es zählt der früheste Tag im Satz. |
| R2 (falsch) | Das Ausstellungsdatum einer Wohnungsgeberbestätigung konnte als Einzugstag gelesen werden. | Es zählt der früheste Tag im Satz. |
| W3 | Ware und Vertragstag eingegeben: die Karte nahm den Warentag. Eine Dienstleistung mit Gerät (Internet mit Router) beginnt aber mit dem Vertrag. | Sind beide eingegeben, zählt der frühere Tag. |
| W9 | „Mehrere Lieferungen: die letzte“ ist bei regelmäßigen Lieferungen (Abo) falsch: dort zählt die erste (§ 356 Abs. 2 Nr. 1 d BGB). | Hinweis nennt beide Fälle. |
| W4/W5 | Ohne Eingabe zählt die Karte ab Briefdatum; bei Dienstleistungen liegt der Vertrag oft davor. | Text sagt jetzt: früherer Vertrag oder frühere Lieferung ergibt einen früheren Tag. |

**Behoben am 26.12.2026 (Hinweise, die fehlten):**

| Punkt | Befund | Änderung |
|---|---|---|
| W14 (Text) | Die Widerrufskarte sagte nicht, dass manche Verträge kein Widerrufsrecht haben (§ 312g Abs. 2 BGB). | Satz mit Beispielen (Waren nach Maß, geöffnete versiegelte Hygieneartikel, Tickets für einen festen Termin) und Verweis auf die Widerrufsbelehrung; § 312g Abs. 2 BGB bei den Quellen. |
| F3 | Rundfunkbeitrag: „unterschreiben“ fehlte beim Formular. | Ergänzt. |
| U4 | „Damit gilt auch das Arbeitslosengeld als beantragt“ (§ 323 Abs. 1 S. 2 SGB III); die Agentur verlangt den Antrag aber als eigenen Schritt. | Satz ergänzt: Antrag auf Arbeitslosengeld als eigenen Schritt bald ausfüllen. |
| G2 | Link jobcenter.digital leitete weiter. | Link auf die Seite der Bundesagentur zum Weiterbewilligungsantrag; Text nennt online, schriftlich, persönlich oder telefonisch (so die Seite der Bundesagentur). |
| W14 (Rest) | Die Widerrufskarte erschien auch, wenn der Brief sagt, dass kein Widerrufsrecht besteht. | Dann erscheint statt der Karte ein neutraler Hinweis ohne Frist (K13). Frage an Sie: Ist der Wortlaut von K13 neutral genug? |
| W10 | Strom, Gas, Wasser, Fernwärme und Downloads: die 14 Tage beginnen mit dem Vertrag (§ 356 Abs. 2 Nr. 2 BGB); die Karte nannte nur Waren und Dienstleistungen. | Satz ergänzt. |
| W8 | Ein über die Schnittstelle gesendeter Eingangstag des Briefs konnte den Beginn der Widerrufsfrist nach hinten schieben. | Die Widerrufskarte zählt nie ab dem Eingangstag, nur ab Briefdatum oder dem eingegebenen Waren- oder Vertragstag. |
| C1 | „Höchstens ein Monat Kündigungsfrist“ gilt für Verträge seit dem 1. März 2022 (§ 309 Nr. 9 BGB). | Datum ergänzt. |
| F1 | Rundfunkbeitrag: „Mit diesem Bescheid können Sie … beantragen“ beurteilte den eigenen Fall. | „Wer bestimmte Leistungen bekommt (zum Beispiel …), kann … beantragen. Prüfen Sie auf rundfunkbeitrag.de, ob Ihre Leistung auf der Liste steht.“ (11 Sprachen) |
| D3 | Die Verweis-Karte Kündigung zeigte die Klagefrist als „Erledigen bis“. | Dort jetzt „Letzter Tag für eine Klage (falls Sie klagen wollen)“; am letzten Tag „Heute ist der letzte Tag für eine Klage.“ (11 Sprachen). Frage 6 bleibt: Tag zeigen oder nur auf die Frist hinweisen? |
| F7 | Ob ein formloser Befreiungsantrag angenommen wird, steht auf keiner amtlichen Seite. | Der Entwurf ist jetzt ein Begleitschreiben zum ausgefüllten und unterschriebenen Formular (Abschnitt 5). |
| W13 | Die Widerrufskarte las sich wie eine Aufforderung zu widerrufen (Recht richtig, nur Wortwahl). | Beginnt jetzt mit „Wenn Sie widerrufen möchten:“ (11 Sprachen). |
| J3 | Ob sich die rückwärts gerechneten 3 Monate (§ 38 Abs. 1 SGB III) nach § 26 Abs. 3 SGB X verschieben, ist offen. | Kein späterer Tag mehr auf der Karte; am möglicherweise verschobenen Tag sagt sie „Heute ist der letzte Tag“ statt „vorbei“. Die 3 Tage nach Kenntnis verschieben sich weiter. |

Bestätigt wurden unter anderem: „Grundsicherungsgeld (früher Bürgergeld)“; Unterlagen für die Anmeldung (§ 23 Abs. 1
BMG); Kindergeldantrag online oder unterschrieben auf Papier (§ 67 EStG); Änderungen melden (§ 68 Abs. 1 EStG);
Arbeitslosmeldung online mit eID; die Regeln für Kindergeld, Aufenthaltstitel, Kündigungsschutzklage,
Arbeitslosmeldung und Weiterbewilligung ergeben den richtigen oder einen früheren Tag.

**Offen – bitte bewerten (wir haben nichts geändert):**

| Punkt | Befund | Vorschlag des Agenten |
|---|---|---|
| J1 (nicht geprüft) | Rückwärtsrechnung der 3 Monate: kein amtliches Beispiel. Nach einer Lesart (§§ 187, 188 BGB entsprechend, rückwärts) einen Tag zu spät. | Einen Tag mehr abziehen. Nicht geändert, solange keine Quelle es trägt: Die Karte zeigte sonst einen anderen Tag als die Beispiele der Agentur für Arbeit. Ihre Einschätzung? (Frage 9) |

## 7. Was die App nicht tut

- Sie prüft nicht, ob eine Kündigung, ein Bescheid oder ein Vertrag wirksam ist, und beurteilt keinen Einzelfall.
- Sie zeigt Karten nur für diese festen Situationen. Bei Kündigung durch Arbeitgeber oder Vermieter verweist sie
  nur auf Beratung.
- Das KI-Modell rechnet keine Frist. Es darf nur sagen, welche Situation passt („Bitte prüfen“). Ein Datum, das das
  Modell liest, wird nie als Eingangstag, Ankunftstag der Ware oder Tag des Vertragsschlusses genommen.
- Ist ein Datum unsicher, fragt die Karte nach oder nimmt den früheren Tag.
- Sie sendet, zahlt und unterschreibt nichts. Briefentwürfe sind als KI-Text gekennzeichnet; die Person prüft und
  sendet selbst.
- Die Karten werden auf dem PC berechnet; der Brief wird dafür nicht ins Internet gesendet.
- Ohne ausdrückliches Einschalten erscheint keine Karte.

## 8. Fragen an Sie

1. **Rechtsdienstleistung?** Sind die Karten eine Rechtsdienstleistung nach § 2 Abs. 1 RDG (Prüfung im Einzelfall)
   oder allgemeine Information, ähnlich dem Vertragsgenerator im Smartlaw-Urteil (BGH, 09.09.2021, I ZR 113/20)?
2. **§ 6 Abs. 2 RDG:** Falls ja: Welche Anleitung durch eine qualifizierte Person reicht für eine kostenlose App?
   Einmalige Durchsicht, Durchsicht bei jeder Änderung einer Karte, oder regelmäßig? Für jede Sprache?
3. **Wortwahl:** Klingen „Was Sie tun können“, „Erledigen bis“ und „Handeln Sie heute“ nach Rat im Einzelfall? Eine
   Prüfung unserer Texte schlägt vor: „Was man üblicherweise tut“ und „Üblicher letzter Tag“. Ihre Empfehlung?
4. **Hinweis:** Reicht der Hinweis in Abschnitt 3? Vorschlag: „StarkLLM schaut sich Ihren Einzelfall nicht an“ statt
   „StarkLLM prüft nicht, ob Ihr Fall richtig ist“.
5. **Widerruf:** Die Karte rechnet immer die kurze Frist von 14 Tagen. Sie weiß nicht, ob die Widerrufsbelehrung
   richtig war (dann gälte eine längere Frist, § 356 Abs. 3 BGB). Ist das als „früherer Tag“ vertretbar? Sind die
   Regeln zum Beginn (Ware, Dienstleistung, Briefdatum) richtig dargestellt?
6. **Verweis-Karte Kündigungsschutzklage:** Die Karte nennt den Tag „3 Wochen nach Zugang“. Soll sie den Tag zeigen
   oder nur auf die Frist hinweisen?
7. **Entwürfe (Abschnitt 5):** Sind die drei Vorlagen so in Ordnung? Insbesondere: Wird ein formloser Antrag auf
   Befreiung vom Rundfunkbeitrag angenommen, oder soll die Karte nur auf das Formular verweisen?
8. **Übersetzungen:** Genügt die Prüfung der deutschen Texte, wenn die anderen 10 Sprachen sinngleich übersetzt sind?
   Braucht es den Satz „Maßgeblich ist der deutsche Text“?

9. **Rückwärtsfrist (J1, J3):** Endet die Arbeit am 30.06., ist der letzte Tag für die Arbeitsuchendmeldung der
   30.03. (so rechnet die Karte) oder der 29.03.? Und verschiebt sich ein solcher Tag, wenn er auf ein Wochenende fällt?

10. **Neue Karten K14–K16:** siehe Teil C der Fragenliste.

Dieselben Fragen mit kurzer Begründung, deutsch und englisch: `docs/legal/lawyer-questions-action-cards.md`.

## 9. Wo was steht

| Was | Datei |
|---|---|
| Kartentexte (11 Sprachen), Quellen, Beratung | `backend/app/services/action_cards/cards/*.json` |
| Hinweise und Wörter um die Karten | `backend/app/services/action_cards/texts.json` |
| Fristberechnung, Feiertage | `backend/app/services/action_cards/rules.py`, `holidays_de.py` |
| Erkennung von Situation und Daten | `backend/app/services/action_cards/matcher.py` |
| Briefentwürfe | `backend/app/services/action_cards/drafts.py` |
| Bildschirm | `frontend/src/components/ActionCards.jsx` |
| Tests mit erfundenen Briefen | `backend/tests/test_action_cards.py`, `backend/tests/test_action_card_letters.py` |
| Ausführliches Prüfpaket vom 24.12.2026 | `docs/legal/lawyer-review-948.md` |
