# Prüfpaket für die anwaltliche Durchsicht · Review pack for the lawyer (PR #948)

Stand / as of: 24.12.2026 · Karten-Version / card version: `checked_on` 2026-12-23 · Code: branch `feat/law-action-cards`

## Worum es geht · What this is about

**DE.** StarkLLM ist eine App, die auf dem eigenen PC läuft und Briefe liest. PR #948 fügt „Handlungskarten“ für
amtliche Briefe hinzu: Erkennt die App einen Brief aus einer festen Liste von Situationen, zeigt sie, was zu tun ist,
bis wann (vom Programm gerechnet, nie vom Sprachmodell), die Rechtsgrundlage mit Link, die offizielle Seite,
Beratungsstellen und bei drei Karten einen deutschen Briefentwurf. Die Funktion ist **ausgeschaltet** und wird erst
nach Ihrer Durchsicht eingeschaltet. Die Nutzerin oder der Nutzer sendet alles selbst; die App sendet, zahlt und
unterschreibt nichts.

Wir bitten um eine Einschätzung zu jeder Aussage unten und zu den Fragen am Ende. Unsere eigene Bewertung je Zeile:

- **sicher** – entspricht nach unserer Lesart dem Gesetzestext; Bestätigung genügt.
- **Anwalt** – wir sind unsicher oder die Aussage ist vereinfacht; bitte prüfen.
- **entfernen** – wir schlagen vor, die Aussage (oder Regel) vor der Freigabe zu streichen oder zu ändern.

**EN.** StarkLLM is an app that runs on the user's own PC and reads letters. PR #948 adds action cards for official
letters: when a letter fits one situation of a closed list, the card shows what to do, by when (counted by code, never
by the language model), the legal source with a link, the official page, advice services and, for three cards, a
German draft letter. The feature is **off** and stays off until this review. The user sends everything personally; the
app never sends, pays or signs.

Our own rating per line: **safe** (matches the statute as we read it; please confirm), **needs lawyer** (unsure or
simplified; please check), **remove** (we propose to drop or change it before release).

## Wo die Aussagen stehen · Where the statements live

| Was / What | Datei / File |
|---|---|
| Kartentexte in 11 Sprachen, Quellen, Beratungsstellen / card texts, sources, advice services | `backend/app/services/action_cards/cards/*.json` |
| Wörter um die Karten (Hinweise, Fristtexte) / words around the cards | `backend/app/services/action_cards/texts.json` |
| Fristberechnung / deadline arithmetic | `backend/app/services/action_cards/rules.py`, `holidays_de.py` |
| Erkennung der Situation und der Daten / matching the situation and dates | `backend/app/services/action_cards/matcher.py` |
| Briefentwürfe / drafts | `backend/app/services/action_cards/drafts.py` |
| Faktenprüfung vom 23.12.2026 / fact check | outside the repository (`plan-2026-12-23/law-phase0.md`); its results are summarised below |

Zitiert werden die deutschen Texte, wie sie in der App erscheinen; die übrigen zehn Sprachen sind Übersetzungen davon.
The German texts are quoted as shown in the app; the other ten languages translate them.

---

## A. Allgemeine Aussagen · General statements

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| A1 | „Allgemeine Information, keine Rechtsberatung. StarkLLM prüft nicht, ob Ihr Fall richtig ist. Prüfen Sie die Daten in Ihrem Brief.“ / "General information, not legal advice. …" | §§ 2, 3 RDG | **Anwalt / needs lawyer** | DE: Die Karte rechnet eine Frist aus dem Datum des konkreten Briefs. Ist das noch allgemeine Information oder schon Prüfung einer konkreten fremden Angelegenheit (§ 2 Abs. 1 RDG)? Reicht der Hinweis? EN: The card counts a deadline from the user's own letter. Is that still general information under the RDG, and is the notice enough? |
| A2 | Entwurf: „Automatisch von StarkLLM geschrieben, einer KI-App. Prüfen Sie jede Zeile und füllen Sie die [Klammern] aus, bevor Sie ihn selbst senden.“ | Art. 50 VO (EU) 2024/1689 (KI-VO) | **sicher / safe** | DE: Die Entwürfe sind feste Vorlagen ohne Sprachmodell; die Kennzeichnung geht über die Pflicht hinaus. EN: drafts are fixed templates, no model; the label is more than required. |
| A3 | „Das KI-Modell meint, dass es in diesem Brief darum geht. Bitte prüfen.“ (nur wenn keine Wortregel passte) | – | **sicher / safe** | DE: Das Modell darf nur eine Situation der festen Liste und Daten aus dem Brief nennen. EN: the model may only name a listed situation and dates written in the letter. |
| A4 | „Hier braucht es eine rechtliche Einschätzung. StarkLLM kann Ihren Fall nicht beurteilen: Fragen Sie eine Beratungsstelle oder einen Anwalt.“ | – | **sicher / safe** | Verweiskarten (Kündigung durch Arbeitgeber, Vermieter) / referral cards. |
| A5 | „Nach dem Gesetz verschiebt sich der letzte Tag auf den {Datum} (Wochenende oder Feiertag). Sicherer ist der frühere Tag.“ | § 193 BGB | **Anwalt / needs lawyer** | DE: Nur beim Widerruf. Ohne Bundesland nur bundesweite Feiertage; dann kann der gezeigte gesetzliche Tag zu früh sein (nie zu spät). EN: only for withdrawal; without the Land only nationwide holidays count, so the legal day shown can be too early, never too late. |
| A6 | Neu: „Heute ist der letzte Tag. Handeln Sie heute.“ am letzten Tag selbst, und danach „Dieser Tag ist schon vorbei. Prüfen Sie das Datum und fragen Sie eine Beratungsstelle, was Sie noch tun können.“ | – | **sicher / safe** | DE: Ersetzt die bisherige Anzeige ohne Warnung (siehe C5). EN: replaces the earlier view without a warning (see C5). |
| A7 | Fristen, deren Verschiebung über Wochenende/Feiertag nicht geklärt ist, zeigen den **früheren** Tag. / Where a weekend move is unclear, the **earlier** day is shown. | § 26 Abs. 3 SGB X, § 193 BGB, § 222 ZPO | **Anwalt / needs lawyer** | DE: Bewusst vorsichtig. Bitte bestätigen, dass ein zu früher Tag keinen Schaden anrichten kann. EN: deliberately cautious; please confirm an early day cannot harm. |

## B. Die Karten · The cards

### B1 Arbeitsuchend melden · job-seeking registration (`de.sgb3.job_seeking`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B1.1 | Frist: spätestens 3 Monate vor dem Ende der Arbeit / at the latest 3 months before the job ends | § 38 Abs. 1 S. 1 SGB III | **sicher / safe** | |
| B1.2 | Weniger als 3 Monate: innerhalb von 3 Tagen nach Kenntnis, ab Briefdatum gezählt (oder ab eingegebenem Eingangstag) / within 3 days of knowing | § 38 Abs. 1 S. 2 SGB III; § 26 Abs. 1 SGB X i. V. m. § 187 Abs. 1 BGB | **sicher / safe** | DE: Briefdatum statt Zugang ist früher, also vorsichtig. EN: letter date is earlier than receipt: cautious. |
| B1.3 | „Wer sich zu spät meldet, kann eine Woche Arbeitslosengeld verlieren (Sperrzeit).“ | § 159 Abs. 1 S. 2 Nr. 9, Abs. 6 SGB III | **sicher / safe** | DE: Nr. 9 (nicht Nr. 7, wie im ersten Plan). |
| B1.4 | „Das gilt auch, wenn Sie gegen das Ende der Arbeit klagen.“ | § 38 Abs. 1 S. 3 SGB III | **sicher / safe** | |
| B1.5 | „online, per Telefon 0800 4 555500 oder vor Ort. Nutzen Sie nur einen Weg.“ | arbeitsagentur.de | **sicher / safe** | DE: Telefonnummer kann sich ändern; Datum der Prüfung steht auf der Karte. |
| B1.6 | Keine Karte bei betrieblichem Berufsausbildungsverhältnis / no card for a company training contract | § 38 Abs. 1 S. 5 SGB III | **sicher / safe** | |

### B2 Arbeitslos melden · registering as unemployed (`de.sgb3.unemployment`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B2.1 | Frist: spätestens am ersten Tag ohne Arbeit; möglich bis 3 Monate vorher | §§ 137 Abs. 1, 141 Abs. 1 SGB III | **sicher / safe** | |
| B2.2 | „Damit gilt auch das Arbeitslosengeld als beantragt.“ | § 323 Abs. 1 S. 2 SGB III | **sicher / safe** | |
| B2.3 | „Arbeitslosengeld gibt es erst ab der Arbeitslosmeldung … Die Arbeitsuchendmeldung reicht dafür nicht.“ | § 137 Abs. 1 Nr. 2 SGB III | **sicher / safe** | |
| B2.4 | Online nur mit Ausweis mit Online-Funktion (eID) | arbeitsagentur.de | **sicher / safe** | |

### B3 Vertrag kündigen · cancelling a consumer contract (`de.bgb.contract_cancel`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B3.1 | „Bei vielen verlängerten Verträgen darf die Kündigungsfrist höchstens einen Monat betragen.“ | § 309 Nr. 9 b, c BGB | **Anwalt / needs lawyer** | DE: Gilt nur für AGB und für Verträge ab 1.3.2022 (Übergangsrecht Art. 229 EGBGB nicht gelesen). Ist „bei vielen“ ausreichend vorsichtig? EN: only standard terms, only contracts from 1 March 2022 (transition rule not read). |
| B3.2 | „Online geschlossene Verträge brauchen auf der Webseite einen Button ‚Verträge hier kündigen‘.“ | § 312k Abs. 1, 2 BGB | **Anwalt / needs lawyer** | DE: Zu weit: nur entgeltliche Dauerschuldverhältnisse mit Verbrauchern über eine Webseite, mit Ausnahmen. Vorschlag: „Viele online geschlossene Abos …“. EN: too broad; proposal "many subscriptions made online …". |
| B3.3 | „Eine Kündigung über den Button muss das Unternehmen bestätigen.“ | § 312k Abs. 4 BGB | **sicher / safe** | |
| B3.4 | Entwurf: „hiermit kündige ich den oben genannten Vertrag zum nächstmöglichen Zeitpunkt“ | – | **sicher / safe** | DE: Nennt kein Datum, behauptet keine eingehaltene Frist. |
| B3.5 | Erkennung über Wörter wie „verlängert sich“, „Preiserhöhung“, „Mitgliedschaft“ / matched by words such as … | – | **Anwalt / needs lawyer** | DE: Eine Preiserhöhung kann ein Sonderkündigungsrecht auslösen, das die Karte nicht erwähnt. Sollte sie es erwähnen oder schweigen? EN: a price rise may give a special right to cancel, which the card does not mention. |

### B4 Widerruf · withdrawal from an online or phone contract (`de.bgb.withdrawal`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B4.1 | 14 Tage, ab Briefdatum gezählt (bei Waren: ab Erhalt) | § 355 Abs. 2, § 356 Abs. 2 Nr. 1 BGB | **sicher / safe** | DE: Ohne eingegebenen Erhalt zählt das Briefdatum der Bestätigung: früher als der Erhalt, also vorsichtig. |
| B4.2 | „Ein Grund ist nicht nötig. Es genügt, ihn rechtzeitig abzusenden.“ | § 355 Abs. 1 S. 4, 5 BGB | **sicher / safe** | |
| B4.3 | „Bei Dienstleistungen kann das Recht früher enden: Lesen Sie die Widerrufsbelehrung.“ | § 356 Abs. 4, 5 BGB | **sicher / safe** | |
| B4.4 | Titel „Widerruf eines Online- oder Telefonvertrags“ erscheint bei jedem Brief mit Widerrufsbelehrung und Bestellwort | §§ 312g, 312c BGB | **Anwalt / needs lawyer** | DE: Die Karte prüft die Ausnahmen (§ 312g Abs. 2 BGB) nicht. Reicht „Lesen Sie die Widerrufsbelehrung“ oder braucht es „wenn Sie ein Widerrufsrecht haben“? EN: exceptions are not checked; is a conditional wording needed? |
| B4.5 | Letzter Tag auf Samstag/Sonntag/Feiertag → nächster Werktag | § 193 BGB | **Anwalt / needs lawyer** | DE: Gilt § 193 BGB für die Widerrufsfrist? Die Karte zeigt beide Tage und rät zum früheren. |
| B4.6 | Entwurf: eigener kurzer Text, nicht das Muster-Widerrufsformular | Anlage 2 zu Art. 246a § 1 Abs. 2 S. 1 Nr. 1 EGBGB | **Anwalt / needs lawyer** | DE: Das amtliche Muster wurde nicht gelesen. Sollen wir es wörtlich übernehmen? EN: should the official model form be used word for word? |
| B4.7 | Entwurf nennt jetzt das Datum des Schreibens und – wenn eingegeben – den Tag des Erhalts; „Bestellt am“ bleibt offen | – | **sicher / safe** | siehe C4 / see C4 |

### B5 Rundfunkbeitrag Befreiung · broadcasting-fee exemption (`de.rundfunk.exemption`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B5.1 | „Mit diesem Bescheid können Sie die Befreiung vom Rundfunkbeitrag beantragen.“ – Karte erscheint bei Bescheiden über Bürgergeld, Grundsicherung, Sozialhilfe, Asylbewerberleistungen, BAföG/Ausbildungsförderung **und Wohngeld** | § 4 Abs. 1 RBStV (nicht gelesen); rundfunkbeitrag.de | **entfernen / remove** (Wohngeld, **erledigt / done**) · **Anwalt / needs lawyer** (BAföG) | DE: Wohngeld ist nach unserer Kenntnis kein Befreiungsgrund nach § 4 Abs. 1 RBStV; ein Wohngeldbescheid bringt die Karte nicht mehr (siehe C7). BAföG nur bei Wohnen außerhalb der Eltern: bitte prüfen, ob die Karte dafür eine Bedingung braucht. EN: a housing-benefit decision no longer brings the card (C7); student aid only when not living with the parents. |
| B5.2 | „Sie kommt nicht automatisch“ | rundfunkbeitrag.de | **sicher / safe** | |
| B5.3 | „Die Befreiung beginnt mit dem Beginn Ihrer Leistung. Frühere Zeit zählt höchstens 3 Jahre ab dem Antrag zurück.“ | rundfunkbeitrag.de (§ 4 Abs. 4 RBStV nicht gelesen) | **Anwalt / needs lawyer** | DE: Der erste Plan nannte „nur bei Antrag binnen 2 Monaten“; die Karte folgt dem Portal. Bitte am Staatsvertrag prüfen. EN: please check against the treaty text. |
| B5.4 | Entwurf: Antrag auf Befreiung an den Beitragsservice | – | **Anwalt / needs lawyer** | DE: Der Beitragsservice verlangt sein Formular; ist ein formloser Antrag wirksam? EN: is an informal application valid, or only the form? |

### B6 Kindergeld · child benefit (`de.estg.child_benefit`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B6.1 | „Kindergeld gibt es ab dem Monat der Geburt, rückwirkend aber höchstens für sechs Monate vor dem Monat, in dem der Antrag eingeht.“ | § 66 Abs. 2, § 70 Abs. 1 S. 2 EStG | **sicher / safe** | |
| B6.2 | Frist: Ende des 6. Monats nach dem Geburtsmonat, damit jeder Monat gezahlt wird | § 70 Abs. 1 S. 2 EStG | **sicher / safe** | DE: Beispiel: Geburt im Januar → Antrag bis 31. Juli. |
| B6.3 | „online oder auf Papier mit Ihrer Unterschrift“; „Spätere Änderungen müssen Sie sofort melden.“ | §§ 67, 68 Abs. 1 EStG | **sicher / safe** | DE: „sofort“ für „unverzüglich“ – vereinfacht. |
| B6.4 | Titel „Kindergeld beantragen“ ohne Hinweis auf Anspruchsvoraussetzungen | § 62 EStG | **Anwalt / needs lawyer** | DE: Viele Nutzer sind Zugewanderte; § 62 Abs. 2 EStG schränkt den Anspruch ein. Braucht die Karte „ob Sie Anspruch haben, hängt auch von Ihrem Aufenthaltstitel ab“? EN: many users are immigrants; § 62(2) EStG limits the claim. |

### B7 Anmeldung · address registration (`de.bmg.registration`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B7.1 | „Das Gesetz gibt dafür zwei Wochen nach dem Einzug.“ Frist: Einzugstag + 14 Tage | § 17 Abs. 1 BMG, § 188 Abs. 2 BGB | **sicher / safe** | DE: Keine Wochenendverschiebung (nicht geklärt) – früherer Tag. |
| B7.2 | „Wer ins Ausland zieht und keine neue Wohnung in Deutschland hat, muss sich innerhalb von zwei Wochen abmelden.“ | § 17 Abs. 2 S. 1 BMG | **sicher / safe** | |
| B7.3 | „Manche Orte bieten das online an.“ | – | **sicher / safe** | |

### B8 Aufenthaltstitel verlängern · residence permit (`de.aufenthg.renewal`, nur Anleitung / guide only)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B8.1 | „Wer rechtzeitig beantragt, dessen Titel gilt bis zur Entscheidung weiter (Fiktion). Dafür gibt die Behörde eine Fiktionsbescheinigung.“ | § 81 Abs. 4 S. 1, Abs. 5 AufenthG | **sicher / safe** | |
| B8.2 | „Das gilt nicht für ein Schengen-Visum.“ | § 81 Abs. 4 S. 2 AufenthG | **sicher / safe** | |
| B8.3 | Frist: **Tag vor** dem Ablaufdatum; am Ablauftag selbst: „Heute ist der letzte Tag. Handeln Sie heute.“ / the **day before** the expiry date; on the expiry day itself: "Today is the last day. Act today." | § 81 Abs. 4 S. 1 AufenthG („vor Ablauf“) | **Anwalt / needs lawyer** | siehe C2 / see C2 |
| B8.4 | „Unser Rat: Beginnen Sie ab dem {Datum}. Ämter brauchen oft Zeit.“ (3 Monate vorher) | – (kein Gesetz / not law) | **sicher / safe** | DE: Als Rat gekennzeichnet. |
| B8.5 | „Wenn Sie zu spät sind, fragen Sie eine Beratungsstelle.“ (mbeon) | § 81 Abs. 4 S. 3 AufenthG (nicht gelesen) | **sicher / safe** | |
| B8.6 | Ablaufdatum wurde als **spätestes** Datum aus Sätzen mit „gültig bis“, „Ablauf“, „Verlängerung“ … gelesen | – | **entfernen / remove** (**erledigt / done**) | siehe C6: Termin-Sätze zählen nicht mehr; bei Zweifel fragt die Karte. / appointment sentences no longer count; when unsure the card asks. |

### B9 Fahrgastrechte · rail delay (`de.eu.rail_compensation`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B9.1 | „Mindestens 25 % des Fahrpreises bei 60 bis 119 Minuten Verspätung, 50 % ab 120 Minuten.“ | Art. 19 Abs. 1 VO (EU) 2021/782 | **sicher / safe** | |
| B9.2 | „Die Bahn zahlt innerhalb eines Monats und darf Beträge unter 4 Euro ablehnen.“ | Art. 19 Abs. 7, 8 VO (EU) 2021/782 | **sicher / safe** | DE: „darf“ – höchstens 4 EUR je Fahrkarte. |
| B9.3 | „Nicht bei einer Verspätung, die Sie vor dem Kauf kannten.“ | Art. 19 Abs. 9 VO (EU) 2021/782 | **sicher / safe** | |
| B9.4 | Keine Frist angezeigt („Handeln Sie bald“) | Art. 28 VO (EU) 2021/782 (Verhältnis zu Kap. III ungeklärt) | **Anwalt / needs lawyer** | DE: Gibt es eine Frist für den Entschädigungsantrag? Außergewöhnliche Umstände (Art. 19 Abs. 10) erwähnt die Karte nicht. |

### B10 Bürgergeld Weiterbewilligung · benefit renewal (`de.sgb2.renewal`)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B10.1 | „Bürgergeld gibt es nur auf Antrag und nicht für die Zeit davor.“ | § 37 Abs. 1, 2 SGB II | **sicher / safe** | |
| B10.2 | Frist: letzter Tag des Bewilligungszeitraums | §§ 37, 41 SGB II | **sicher / safe** | DE: Vorsichtig: Nach § 37 Abs. 2 S. 2 SGB II wirkt ein Antrag auf den Monatsersten zurück; ein Antrag im ersten Monat danach wäre noch rechtzeitig. Die Karte zeigt trotzdem den früheren Tag. |
| B10.3 | „Der Bewilligungszeitraum ist meist ein Jahr, oft sechs Monate.“ | § 41 Abs. 3 SGB II | **Anwalt / needs lawyer** | DE: „oft“ ist eine Wertung; Vorschlag „in der Regel ein Jahr, in manchen Fällen sechs Monate“. |

### B11 Kündigung durch den Arbeitgeber · dismissal (`refer.de.dismissal`, Verweis / referral)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B11.1 | „Eine Klage beim Arbeitsgericht muss innerhalb von 3 Wochen nach Eingang der schriftlichen Kündigung erhoben werden.“ | § 4 S. 1 KSchG | **sicher / safe** | |
| B11.2 | Frist ab Briefdatum (oder eingegebenem Eingang), ohne Verschiebung über das Wochenende | § 4 KSchG, § 222 ZPO (nicht gelesen) | **sicher / safe** | DE: Früherer Tag, vorsichtig. |
| B11.3 | „StarkLLM beurteilt nicht, ob die Kündigung richtig ist.“ + Gewerkschaft, Fachanwalt, Rechtsantragsstelle | – | **sicher / safe** | |
| B11.4 | Gleichzeitig erscheinen B1 und B2 (Arbeitsuchend/Arbeitslos melden) | § 38 Abs. 1 S. 3 SGB III | **sicher / safe** | DE: Rat zur Meldung neben Rat zur Klage. |

### B12 Kündigung durch den Vermieter · landlord's notice (`refer.de.tenancy`, Verweis / referral)

| # | Aussage (DE) / Statement (EN) | Quelle / Source | Bewertung / Rating | Anmerkung / Note |
|---|---|---|---|---|
| B12.1 | Rechtsgrundlage auf der Karte: **§ 568 BGB** | § 568 BGB | **Anwalt / needs lawyer** | siehe C1 / see C1 |
| B12.2 | „Ob die Kündigung wirksam ist und welche Fristen gelten, hängt von Ihrem Fall ab. StarkLLM kann das nicht beurteilen.“ | – | **sicher / safe** | |
| B12.3 | „Holen Sie bald Rat bei einem Mieterverein oder einem Anwalt. Unterschreiben Sie vorher nichts.“ | – | **Anwalt / needs lawyer** | DE: „Unterschreiben Sie vorher nichts“ ist ein konkreter Rat. Zulässig nach RDG? EN: is "sign nothing before that" acceptable under the RDG? |

---

## C. Zweifel aus der Durchsicht · Doubts found in review

| # | Zweifel / Doubt | Bewertung / Rating | Stand / Status |
|---|---|---|---|
| C1 | **§ 568 BGB ungeprüft.** Die Mietkarte nennt § 568 BGB (Schriftform, Hinweis auf Widerspruch), doch die Faktenprüfung hat § 568 nicht gelesen; § 574b BGB (Widerspruchsfrist) ebenfalls nicht. DE: Ist § 568 die richtige Quelle, oder § 573/§ 574/§ 574b BGB? EN: § 568 BGB was cited but not read in the fact check. Is it the right source? | **Anwalt / needs lawyer** | offen / open |
| C2 | **Aufenthaltstitel: Antrag „am Tag vor dem Ablauf“.** § 81 Abs. 4 S. 1 AufenthG verlangt den Antrag „vor Ablauf“. Ein Titel „gültig bis 30.06.2027“ läuft nach unserer Lesart erst mit Ende dieses Tages ab; ein Antrag am 30.06. wäre noch rechtzeitig. Die Karte zeigt den 29.06. als „Erledigen bis“ und am 30.06. „Heute ist der letzte Tag. Handeln Sie heute.“; „vorbei“ erst ab dem 01.07. EN: the card shows the day before expiry as "do it by"; on the expiry day itself it says "today is the last day, act today"; "passed" only from the day after. Bitte bestätigen, dass der Ablauftag selbst noch rechtzeitig ist. / Please confirm that the expiry day itself is still in time. | **Anwalt / needs lawyer** | umgesetzt nach Entscheidung des Inhabers vom 24.12.2026, Bestätigung offen / done per the owner's decision of 24 Dec 2026, confirmation open. Test `test_the_expiry_day_itself_is_today_not_passed` |
| C3 | **Fristtext nach Eingabe des Eingangstags.** Nach Eingabe des Eingangstags stand weiter „ab Briefdatum gezählt“. EN: after the user typed in the arrival day the text still said "counted from the letter date". | **entfernen / remove** (Fehler / bug) | **behoben / fixed** in #948 (commit `8bdf290`): eigener Text in 11 Sprachen, Test `test_received_day_typed_by_the_user_counts` |
| C4 | **Widerrufsentwurf ohne Datum.** Der Entwurf ließ das Datum des Schreibens und den Tag des Erhalts offen, auch wenn beide bekannt waren. EN: the draft left the letter's date and the arrival day blank although both were known. | **entfernen / remove** (Fehler / bug) | **behoben / fixed** in #948 (commit `582ac08`): „Ihr Schreiben vom …“ und „Erhalten am …“ (nur wenn eingegeben); „Bestellt am“ bleibt offen. Test `test_withdrawal_draft_names_the_letter_and_the_day_it_arrived` |
| C5 | **Verstrichene Fristen ohne Warnung.** Ein Tag in der Vergangenheit wurde wie eine offene Frist gezeigt („Erledigen bis 18.12.2026“). EN: a past day was shown like an open deadline. | **entfernen / remove** (Fehler / bug) | **behoben / fixed** in #948 (commit `582ac08`): Warnung A6, beim Widerruf erst nach dem gesetzlichen (verschobenen) Tag. Test `test_a_passed_day_is_flagged` |
| C6 | **„zum“-Heuristik für das Enddatum.** Das Ende des Arbeitsverhältnisses ist das erste Datum nach dem Briefdatum in einem Satz mit „zum“, „endet“, „Ende“ … Beispiel: „Bitte geben Sie Ihren Laptop bis zum 05.01.2027 zurück. Das Arbeitsverhältnis endet am 31.03.2027.“ → Ende = 05.01.2027; die Karte zeigt dann „Arbeitslos melden bis 06.01.2027“ statt 01.04.2027 und eine falsche Drei-Tage-Frist. Ähnlich beim Aufenthaltstitel (B8.6): ein späterer Termin wird als Ablauf gelesen. EN: the end date is the first later date in a sentence with "zum"; a return date for a laptop becomes the job end. Same pattern for the permit expiry. | **entfernen / remove** (in dieser Form / in this form) | **behoben / fixed**: Sätze mit „zurück“, „Rückgabe“, „Termin“ (außer „zum nächstmöglichen Termin“), „vorsprechen“ zählen nie als Ende oder Ablauf; bleiben mehrere Daten und nennt nicht genau eines das Ende selbst („endet“, „Arbeitsverhältnis“, „gültig bis“ …), fragt die Karte nach dem Tag. / sentences about giving back or appointments never count; when more than one date is left and not exactly one names the end itself, the card asks for the day. Test `test_a_return_or_appointment_date_is_never_the_end` |
| C7 | **Wohngeld löste die Rundfunk-Karte aus** (B5.1). / A housing-benefit decision brought the broadcasting-fee card. | **entfernen / remove** | **behoben / fixed**: Wohngeld ist aus der Erkennung genommen. Test `test_housing_benefit_brings_no_broadcasting_fee_card` |

## D. Fragen an Sie · Questions for you

1. **RDG:** Sind Karten, die aus dem Datum des eigenen Briefs eine Frist errechnen, mit dem Hinweis A1 als allgemeine
   Information zulässig? Was müsste sich ändern? / Are cards that count a deadline from the user's own letter allowed
   as general information with notice A1? What would have to change?
2. **Haftung / liability:** Reicht die Regel „im Zweifel der frühere Tag“ (A7), oder sollen unklare Fristen gar nicht
   angezeigt werden? / Is "the earlier day when unclear" enough, or should unclear deadlines not be shown at all?
3. **Entwürfe / drafts:** Sollen Widerruf und Kündigung das amtliche Muster bzw. eine geprüfte Vorlage wörtlich
   verwenden (B4.6, B5.4)? / Should drafts use the official model form or a reviewed template word for word?
4. **Zielgruppe / audience:** Viele Nutzer sind Zugewanderte und lesen die Karten auf Persisch, Arabisch, Türkisch.
   Braucht jede Übersetzung eine eigene Prüfung, oder genügt die deutsche Fassung als verbindlich mit Hinweis? / Does
   every translation need review, or is the German text binding with a notice?
5. **Zeilen „Anwalt“ / lines rated "needs lawyer":** A1, A5, A7, B3.1, B3.2, B3.5, B4.4–B4.6, B5.1 (BAföG), B5.3,
   B5.4, B6.4, B8.3, B9.4, B10.3, B12.1, B12.3, C1, C2.

## E. Was die App nicht tut · What the app does not do

Keine Anmeldung bei Portalen, kein Absenden, keine Zahlung, keine Unterschrift. Kein Sprachmodell rechnet Fristen oder
schreibt Entwürfe. Der Brief verlässt den PC nicht: das optionale Modell ist ein lokales. Die Funktion bleibt
ausgeschaltet (`STARKLLM_ACTION_CARDS`), bis diese Durchsicht abgeschlossen ist.

No sign-in to portals, no sending, no payment, no signature. No language model counts deadlines or writes drafts. The
letter does not leave the PC: the optional model is a local one. The feature stays off (`STARKLLM_ACTION_CARDS`) until
this review is done.
