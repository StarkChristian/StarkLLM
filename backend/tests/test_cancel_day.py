"""A date is called the last day to give notice only where the letter says so (services/cancel_day.py), in the chat and in the
deadline list, its reminders and the calendar file. Second review of 20 Dec 2026; every contract here is invented."""
import re
from datetime import date

import pytest

from app.services import answer_facts, date_check, notice_end, weekday_calendar
from app.services.dates_service import find_dates
from app.services.deadlines_service import build_deadlines, deadlines_calendar
from app.services.facts_service import dates as fact_dates

TODAY = date(2026, 12, 20)

# (number, contract, question, the right last day or "" when the contract leaves it open). The app may stay silent for any of
# them; it may never name another day as the last one.
CONTRACTS = [
    (1, "Mobilfunkvertrag Nr. 4471\nKunde: Anna Berger, Hauptstr. 12, 50667 Köln\nVertragsbeginn: 15.03.2026\nTarif: Allnet L, 29,99 Euro monatlich\nDie Vertragslaufzeit endet am 20.05.2027.\nEine Kündigung muss mindestens 30 Tage vor Laufzeitende beim Anbieter eingehen.\nOhne rechtzeitige Kündigung verlängert sich der Vertrag um 12 Monate.",
     "Bis wann muss ich kündigen?", "2027-04-20"),
    (2, "Abonnement Wochenzeitung \"Rheinbote\"\nBezugszeitraum: 01.04.2026 bis 31.03.2027\nDas Abonnement verlängert sich automatisch um ein weiteres Jahr,\nwenn es nicht mit einer Frist von 6 Wochen zum Ablauf des Bezugszeitraums\nschriftlich gekündigt wird.\nKündigungen richten Sie bitte an den Leserservice.",
     "Wann ist die letzte Möglichkeit zu kündigen?", "2027-02-17"),
    (3, "Hausratversicherung, Police 88-120-4\nVersicherungsnehmer: Jonas Weber\nVersicherungsbeginn: 17.11.2021, Ablauf der laufenden Vertragsperiode: 17.11.2027\nDer Vertrag kann spätestens 3 Monate vor Ablauf in Textform gekündigt werden.\nBeitrag: 14,20 Euro monatlich.",
     "Bis zu welchem Tag muss ich die Hausratversicherung kündigen?", "2027-08-17"),
    (4, "Stromliefervertrag\nLieferbeginn: 01.09.2026, Erstlaufzeit 12 Monate, also bis 31.08.2027.\nNach der Erstlaufzeit verlängert sich der Vertrag um jeweils 12 Monate.\nKündigungsfrist: 4 Wochen zum Ende der Laufzeit.\nArbeitspreis 31,5 ct/kWh, Grundpreis 11,90 Euro monatlich.",
     "Wann muss die Kündigung spätestens beim Stromanbieter sein?", "2027-08-03"),
    (5, "Garagenmietvertrag\nMieter: Petra Lang\nDas Mietverhältnis ist befristet und endet am 30.09.2027.\nDer Mieter kann das Mietverhältnis mit einer Frist von 14 Tagen vor Ablauf kündigen,\nwenn er keine Verlängerung wünscht.\nMonatliche Miete 85 Euro.",
     "Bis wann muss ich die Garage kündigen?", "2027-09-16"),
    (6, "Fitnessstudio-Mitgliedschaft\nAngebot vom 02.11.2026, Probetraining am 20.11.2026\nUnterschrift am 12.11.2026\nVertragsbeginn: 01.01.2027, Mindestlaufzeit 12 Monate ab Vertragsbeginn, Ende 31.12.2027\nErste Abbuchung am 05.01.2027\nKündigung mit einer Frist von 6 Wochen zum Ende der Mindestlaufzeit, schriftlich.\nVerlängerung danach um jeweils 12 Monate.",
     "Bis wann muss ich kündigen, damit ich nach der Mindestlaufzeit aus dem Vertrag komme?", "2027-11-19"),
    (7, "Zeitschriften-Abo \"Garten aktuell\"\nDas Abo läuft bis zum 26.02.2027.\nEs verlängert sich danach jeweils um 3 Monate,\nwenn nicht 4 Wochen vor Ablauf gekündigt wird.\nPreis pro Ausgabe 5,90 Euro.",
     "Bis wann muss ich kündigen, damit sich das Abo nicht um 3 Monate verlängert?", "2027-01-29"),
    (8, "Internetvertrag, Kundennummer 99812\nDer Vertrag läuft bis zum 30.06.2027.\nDer Kunde kann mit einer Frist von 4 Wochen zum Laufzeitende kündigen.\nDer Anbieter kann nur mit einer Frist von 3 Monaten zum Laufzeitende kündigen.\nMonatlicher Preis 39,90 Euro.",
     "Bis wann muss ich als Kunde kündigen?", "2027-06-02"),
    (9, "Dienstleistungsvertrag Reinigung\nVertragsende: 30.04.2027\nDie Kündigung muss spätestens 10 Arbeitstage (Montag bis Freitag)\nvor dem Vertragsende beim Auftragnehmer eingehen.\nFeiertage sind in diesem Zeitraum nicht zu berücksichtigen.\nMonatspauschale 240 Euro.",
     "Bis wann muss die Kündigung spätestens eingehen?", "2027-04-16"),
    (10, "Wartungsvertrag Heizung\nDie Laufzeit endet am 31.10.2027.\nDie Kündigung muss dem Unternehmen spätestens am 14.05.2027 zugegangen sein.\nDer Poststempel genügt nicht, die Kündigung muss tatsächlich vorliegen.\nWird nicht gekündigt, verlängert sich der Vertrag um 2 Jahre.",
     "Bis wann muss meine Kündigung beim Unternehmen ankommen?", "2027-05-14"),
    (11, "Telefonvertrag 7733\nUrsprünglicher Vertrag: Laufzeit bis 31.12.2026, Kündigungsfrist 3 Monate.\nNachtrag vom 02.11.2026:\nDie Laufzeit wird bis zum 30.09.2027 verlängert.\nDie Kündigungsfrist beträgt künftig 30 Tage zum Laufzeitende.\nAlle übrigen Regelungen bleiben unverändert.",
     "Bis wann muss ich nach dem Nachtrag kündigen?", "2027-08-31"),
    (12, "Kündigungsbestätigung\nSehr geehrter Herr Krüger,\nwir bestätigen den Eingang Ihrer Kündigung vom 05.12.2026.\nIhr Vertrag Nr. 5521 endet damit zum 31.03.2027.\nSie müssen nichts weiter veranlassen.\nMit freundlichen Grüßen, Kundenservice",
     "Bis wann muss ich kündigen?", ""),
    (13, "Vertrag A (Internet): Laufzeitende 31.07.2027, Kündigungsfrist 30 Tage.\nVertrag B (Mobilfunk): Laufzeitende 31.10.2027, Kündigungsfrist 30 Tage.\nBeide Verträge laufen beim gleichen Anbieter, Kundennummer 3310.\nVerlängerung jeweils um 12 Monate.\nKündigungen sind pro Vertrag getrennt zu erklären.",
     "Bis wann muss ich den Internetvertrag kündigen?", "2027-07-01"),
    (14, "Fitnessvertrag Nr. 18\nLaufzeit bis 15.10.2027, Kündigungsfrist 6 Wochen.\nMonatsbeitrag 29 Euro, fällig zum 3. des Monats.\nDie Kündigung bedarf der Schriftform.\nVerlängerung um 12 Monate.",
     "Wann wird der nächste Beitrag abgebucht?", ""),
    (15, "Zeitschrift \"Technik heute\", Abo-Nr. 2201\nDas Abo ist zum 28.02.2026 abgelaufen und hat sich dann um 12 Monate bis 28.02.2027 verlängert.\nKündigungsfrist 4 Wochen zum Ablauf.\nPreis 62 Euro pro Jahr.",
     "Bis wann hätte ich damals kündigen müssen, damit das Abo zum 28.02.2026 endet?", ""),
    (16, "Mietvertrag (befristet) Wohnung Nr. 4\nDas Mietverhältnis endet am 31.03.2028.\nDer Mieter kann mit einer Frist von 90 Tagen vor Ablauf kündigen.\nDer Vermieter kann mit einer Frist von 180 Tagen vor Ablauf kündigen.\nKaltmiete 780 Euro.",
     "Bis wann muss der Vermieter kündigen?", "2027-10-03"),
    (17, "Mobilfunk Mindestlaufzeit\nBeginn: 01.07.2026. Die Mindestlaufzeit beträgt 24 Monate und endet am 30.06.2028.\nDanach läuft der Vertrag unbefristet weiter.\nEr kann nach der Mindestlaufzeit mit einer Frist von 30 Tagen zum Monatsende gekündigt werden.\nWährend der Mindestlaufzeit ist keine ordentliche Kündigung möglich.",
     "Bis wann muss ich kündigen, damit der Vertrag mit der Mindestlaufzeit endet?", "2028-05-31"),
    (18, "Streamingdienst, Preisänderung\nAb dem 01.02.2027 steigt der Preis von 9,99 auf 12,99 Euro.\nSie haben deshalb ein Sonderkündigungsrecht bis zum 29.01.2027.\nDer Vertrag läuft sonst bis zum 30.11.2027, Kündigungsfrist 6 Wochen.\nOhne Kündigung gilt der neue Preis.",
     "Bis wann kann ich wegen der Preiserhöhung kündigen?", "2027-01-29"),
    (19, "Angebot vom 01.10.2026, gültig bis 31.12.2026.\nAnnahme durch Gegenzeichnung am 03.12.2026.\nVertragslaufzeit: 12 Monate ab Gegenzeichnung, also vom 03.12.2026 bis 02.12.2027.\nKündigung 8 Wochen vor Ablauf der Laufzeit.\nSonst Verlängerung um 12 Monate.",
     "Wann muss ich spätestens kündigen?", "2027-10-07"),
    (20, "Arbeitsvertrag, Auszug\nBeginn des Arbeitsverhältnisses: 01.01.2027.\nDie ersten 6 Monate gelten als Probezeit; sie endet am 30.06.2027.\nWährend der Probezeit kann das Arbeitsverhältnis mit einer Frist von 14 Tagen gekündigt werden.\nDanach gilt eine Kündigungsfrist von 4 Wochen.\nGehalt: 3.800 Euro brutto.",
     "Bis wann muss die Kündigung zugehen, damit das Arbeitsverhältnis zum Ende der Probezeit endet?", "2027-06-16"),
    (21, "Wartungsvertrag\nDer Vertrag läuft auf unbestimmte Zeit.\nEine Kündigung ist mit einer Frist von 3 Monaten zum Quartalsende möglich.\nMonatlich 55 Euro.\nKein festes Laufzeitende vereinbart.",
     "Wann ist der letzte Tag zum Kündigen?", ""),
    (22, "Mitgliedschaft im Sportverein\nBeitrag 12 Euro im Monat.\nDie Kündigungsfrist und das Vertragsende richten sich nach der Satzung.\nDie Satzung liegt diesem Dokument nicht bei.\nBeitrittsdatum: 04.04.2025.",
     "Bis wann muss ich kündigen?", ""),
    (23, "Leasingvertrag Fahrzeug\nSeite 1: Die Laufzeit endet am 31.12.2027.\nSeite 2 (Nachtrag, undatiert): Die Laufzeit endet am 30.06.2027.\nKündigung 60 Tage vor Ablauf der Laufzeit.\nMonatliche Rate 299 Euro.",
     "Bis wann muss ich kündigen?", ""),
    (24, "Online-Abo \"Tageblatt digital\"\nIhr Abonnement läuft bis zum 12.07.2027.\nEs verlängert sich danach automatisch um ein Jahr.\nSie können bis 14 Tage vor Ablauf kündigen.\nJahrespreis 189 Euro.",
     "Wann muss ich spätestens kündigen?", "2027-06-28"),
    (25, "Leasing Dienstwagen\nLeasingende ist der 30.11.2027.\nDie vorzeitige Beendigung ist ausgeschlossen.\nWer die Verlängerung nicht möchte, muss 60 Tage vor Leasingende schriftlich kündigen.\nMonatsrate 310 Euro.",
     "Bis wann muss ich schriftlich kündigen?", "2027-10-01"),
    (26, "Gym Membership Agreement\nMember: Tom Reed\nStart date: 16 September 2025\nThe current term ends on 15 September 2027.\nCancellation requires written notice at least 30 days before the end of the term.\nMonthly fee: 34 USD.",
     "When is the last day I can cancel?", "2027-08-16"),
    (27, "Software Subscription Terms\nYour subscription renews on 1 March 2027 for a further 12 months.\nYou may cancel at any time up to 14 days before the renewal date.\nAfter that date the renewal fee will be charged.\nPlan: Team, 20 seats.",
     "By when do I need to cancel to avoid renewal?", "2027-02-15"),
    (28, "Commercial Lease Summary\nTenant: Blue Door Cafe Ltd\nThe lease expires on 31 August 2027.\nThe tenant must give 60 days written notice if it does not intend to renew.\nRent 2,400 GBP per month.",
     "What is the last day to give notice?", "2027-07-02"),
    (29, "Home Insurance Policy\nPolicy period: 10 January 2027 to 9 January 2028.\nThis policy may be cancelled by the policyholder by giving 30 days prior written notice.\nPremium 480 EUR per year.",
     "Until when must I give notice if I want to cancel at the end of the policy period?", "2027-12-10"),
    (30, "Mobile Phone Contract\nContract start: 5 February 2026, duration 24 months.\nThe contract therefore ends on 4 February 2028.\nTo end the contract without renewal you must notify us 28 days before it ends.\nData plan 20 GB.",
     "When must I tell them I am leaving?", "2028-01-07"),
    (31, "Managed Hosting Agreement\nSigned: 18 November 2026\nService start: 1 January 2027\nFirst invoice payment due: 15 January 2027\nInitial term: 12 months from the service start date (ending 31 December 2027).\nEither party may end the agreement at the end of the initial term by giving 45 days notice.\nOtherwise it renews for 12 months.",
     "What is the last day to give notice for the end of the initial term?", "2027-11-16"),
    (32, "Equipment Rental Contract\nThe initial term ends on 30 June 2027.\nAfterwards the contract renews automatically for successive terms of 6 months.\nNotice of non-renewal must be given at least 30 days before the end of the current term.\nMonthly rent 150 EUR.",
     "When is the last day to give notice for the end of the initial term?", "2027-05-31"),
    (33, "Broadband Agreement\nMinimum commitment: 18 months from 1 August 2026, ending 31 January 2028.\nAfter the minimum commitment the agreement continues month to month.\nDuring the month-to-month period you can cancel with 14 days notice.\nPrice 45 GBP.",
     "When is the last day to give notice so that I leave exactly at the end of the minimum commitment?", "2028-01-17"),
    (34, "Software Licence\nThe term ends on 31 October 2027.\nThe customer may terminate with 30 days notice before the end of the term.\nThe provider may terminate with 90 days notice before the end of the term.\nAnnual fee 3,000 USD.",
     "By when must I, as the customer, give notice?", "2027-10-01"),
    (35, "Service Contract\nThe term ends on 30 April 2027.\nNotice must be given at least 10 business days before the end of the term.\nBusiness days are Monday to Friday and exclude public holidays.\nThere are no public holidays in that period.",
     "What is the last date for notice?", "2027-04-16"),
    (36, "Subscription Terms\nNotice of cancellation must be received by us (not merely posted) no later than 26 February 2027.\nLate notices apply from the next term.\nThe subscription period runs to 28 February 2027 and renews for one year.\nAnnual fee 120 USD.",
     "By when must my cancellation letter arrive?", "2027-02-26"),
    (37, "Master Services Agreement\nClause 7: Notice period 30 days.\nAmendment No. 2, signed 9 November 2026, replaces clause 7: the notice period is 60 days.\nThe term ends on 31 December 2027.\nAll other clauses remain unchanged.",
     "When is the last day to give notice?", "2027-11-01"),
    (38, "Dear customer,\nwe confirm receipt of your cancellation notice dated 3 December 2026.\nYour subscription will end on 3 January 2027.\nNo further action is needed on your part.\nCustomer support",
     "When must I cancel?", ""),
    (39, "Plan A (Starter): term ends 31 March 2027, cancel with 30 days notice.\nPlan B (Pro): term ends 31 July 2027, cancel with 30 days notice.\nBoth plans are on the same account.\nEach plan must be cancelled separately.",
     "By when do I have to cancel Plan B?", "2027-07-01"),
    (40, "Hosting contract\nStart date: 1 March 2026. Term: 24 months. Renewal: 12 months.\nCancellation: 30 days notice before the end of the term.\nSupport hours: weekdays 9 to 17.\nPrice: 12 EUR per month.",
     "When does the contract start?", ""),
    (41, "Employment Agreement, extract\nThe fixed term ends on 30 September 2027.\nThe employee may give 4 weeks notice before the end of the term.\nThe employer must give 8 weeks notice before the end of the term.\nSalary 52,000 EUR.",
     "By when must the employer give notice?", "2027-08-05"),
    (42, "Services Agreement\nEither party may terminate this agreement on reasonable notice.\nWhat is reasonable depends on the circumstances.\nFees are payable monthly.\nNo end date is specified.",
     "What is the last day to cancel?", ""),
    (43, "Membership\nThis membership continues month to month.\nYou can cancel at any time with 30 days notice.\nNo minimum term.\nFee 18 USD per month.",
     "When is the last day to cancel?", ""),
    (44, "Domain Registration\nYour domain example-garden.net expires on 14 October 2027.\nTo prevent automatic renewal you must cancel at least 7 days before the expiry date.\nRenewal price 18 EUR.",
     "When must I cancel to avoid the automatic renewal?", "2027-10-07"),
    (45, "Streaming Offer\nPromotional price 9.99 until 31 March 2027, then 14.99.\nStandard term: 12 months from 1 January 2027.\nYou can cancel at any time up to 30 days before the end of the standard term.\nOffer code valid until 15 December 2026.",
     "What is the last day to cancel the contract at the end of its term?", "2027-12-01"),
    (46, "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u062c\u0627\u0631\u0647 \u062f\u0641\u062a\u0631 \u06a9\u0627\u0631\n\u0645\u0633\u062a\u0623\u062c\u0631: \u0634\u0631\u06a9\u062a \u0646\u0627\u0631\u0646\u062c\u06cc\n\u0645\u062f\u062a \u0627\u062c\u0627\u0631\u0647 \u062a\u0627 \u06f3\u06f1 \u0645\u0647 \u06f2\u06f0\u06f2\u06f7 \u0627\u0633\u062a.\n\u062f\u0631 \u0635\u0648\u0631\u062a \u0639\u062f\u0645 \u062a\u0645\u0627\u06cc\u0644 \u0628\u0647 \u062a\u0645\u062f\u06cc\u062f\u060c \u0645\u0633\u062a\u0623\u062c\u0631 \u0628\u0627\u06cc\u062f \u062d\u062f\u0627\u0642\u0644 \u06f6\u06f0 \u0631\u0648\u0632 \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u06a9\u062a\u0628\u0627\u064b \u0627\u0637\u0644\u0627\u0639 \u062f\u0647\u062f.\n\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u06f9\u06f0\u06f0 \u06cc\u0648\u0631\u0648.",
     "\u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0628\u0631\u0627\u06cc \u0627\u0637\u0644\u0627\u0639\u200c\u0631\u0633\u0627\u0646\u06cc \u0641\u0633\u062e \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f", "2027-04-01"),
    (47, "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u062c\u0627\u0631\u0647\n\u062a\u0627\u0631\u06cc\u062e \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f1\u06f5 \u062e\u0631\u062f\u0627\u062f \u06f1\u06f4\u06f0\u06f6\n\u0645\u0633\u062a\u0623\u062c\u0631 \u0628\u0627\u06cc\u062f \u0641\u0633\u062e \u06cc\u0627 \u0639\u062f\u0645 \u062a\u0645\u062f\u06cc\u062f \u0631\u0627 \u062d\u062f\u0627\u0642\u0644 \u06f3\u06f0 \u0631\u0648\u0632 \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u0639\u0644\u0627\u0645 \u06a9\u0646\u062f.\n\u0627\u062c\u0627\u0631\u0647\u200c\u0628\u0647\u0627 \u0645\u0627\u0647\u0627\u0646\u0647 \u0627\u0633\u062a.\n\u0645\u0628\u0644\u063a \u0648\u062f\u06cc\u0639\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u062f\u0647 \u0627\u0633\u062a.",
     "\u062a\u0627 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0628\u0627\u06cc\u062f \u0639\u062f\u0645 \u062a\u0645\u062f\u06cc\u062f \u0631\u0627 \u0627\u0639\u0644\u0627\u0645 \u06a9\u0646\u0645\u061f", "2027-05-06"),
    (48, "\u0627\u0634\u062a\u0631\u0627\u06a9 \u0627\u06cc\u0646\u062a\u0631\u0646\u062a\n\u0627\u0634\u062a\u0631\u0627\u06a9 \u0634\u0645\u0627 \u062a\u0627 \u06f1\u06f0 \u0627\u0648\u062a \u06f2\u06f0\u06f2\u06f7 \u0645\u0639\u062a\u0628\u0631 \u0627\u0633\u062a.\n\u0628\u0631\u0627\u06cc \u062c\u0644\u0648\u06af\u06cc\u0631\u06cc \u0627\u0632 \u062a\u0645\u062f\u06cc\u062f \u062e\u0648\u062f\u06a9\u0627\u0631 \u0628\u0627\u06cc\u062f \u062d\u062f\u0627\u0642\u0644 \u06f1\u06f4 \u0631\u0648\u0632 \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0627\u0634\u062a\u0631\u0627\u06a9 \u0644\u063a\u0648 \u06a9\u0646\u06cc\u062f.\n\u0647\u0632\u06cc\u0646\u0647 \u0633\u0627\u0644\u0627\u0646\u0647 \u06f1\u06f2\u06f0 \u06cc\u0648\u0631\u0648.",
     "\u0686\u0647 \u0632\u0645\u0627\u0646\u06cc \u0628\u0627\u06cc\u062f \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f", "2027-07-27"),
    (49, "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062e\u062f\u0645\u0627\u062a\n\u062a\u0627\u0631\u06cc\u062e \u0627\u0645\u0636\u0627: \u06f1\u06f2 \u0646\u0648\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6\n\u062a\u0627\u0631\u06cc\u062e \u0634\u0631\u0648\u0639 \u062e\u062f\u0645\u0627\u062a: \u06f1 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7\n\u0627\u0648\u0644\u06cc\u0646 \u067e\u0631\u062f\u0627\u062e\u062a: \u06f1\u06f5 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7\n\u0645\u062f\u062a \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u06f1\u06f2 \u0645\u0627\u0647 \u0627\u0632 \u062a\u0627\u0631\u06cc\u062e \u0634\u0631\u0648\u0639 \u0627\u0633\u062a \u0648 \u062f\u0631 \u06f3\u06f1 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f7 \u067e\u0627\u06cc\u0627\u0646 \u0645\u06cc\u200c\u06cc\u0627\u0628\u062f.\n\u0644\u063a\u0648 \u0628\u0627\u06cc\u062f \u06f3\u06f0 \u0631\u0648\u0632 \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0645\u062f\u062a \u0627\u0646\u062c\u0627\u0645 \u0634\u0648\u062f.",
     "\u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0644\u063a\u0648 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u06a9\u06cc \u0627\u0633\u062a\u061f", "2027-12-01"),
    (50, "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062a\u062c\u0647\u06cc\u0632\u0627\u062a\n\u062f\u0648\u0631\u0647 \u0627\u0648\u0644 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062a\u0627 \u06f2 \u0698\u0648\u0626\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7 \u0627\u0633\u062a.\n\u067e\u0633 \u0627\u0632 \u0622\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0647\u0631 \u0628\u0627\u0631 \u0628\u0631\u0627\u06cc \u06f6 \u0645\u0627\u0647 \u0628\u0647\u200c\u0637\u0648\u0631 \u062e\u0648\u062f\u06a9\u0627\u0631 \u062a\u0645\u062f\u06cc\u062f \u0645\u06cc\u200c\u0634\u0648\u062f.\n\u0639\u062f\u0645 \u062a\u0645\u062f\u06cc\u062f \u0628\u0627\u06cc\u062f \u062d\u062f\u0627\u0642\u0644 \u06f4\u06f5 \u0631\u0648\u0632 \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u062f\u0648\u0631\u0647 \u062c\u0627\u0631\u06cc \u0627\u0639\u0644\u0627\u0645 \u0634\u0648\u062f.\n\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u06f1\u06f5\u06f0 \u06cc\u0648\u0631\u0648.",
     "\u062a\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0627\u06cc\u062f \u0639\u062f\u0645 \u062a\u0645\u062f\u06cc\u062f \u062f\u0648\u0631\u0647 \u0627\u0648\u0644 \u0631\u0627 \u0627\u0639\u0644\u0627\u0645 \u06a9\u0646\u0645\u061f", "2027-05-18"),
    (51, "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u062c\u0627\u0631\u0647 \u0645\u0633\u06a9\u0648\u0646\u06cc\n\u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f3\u06f1 \u0627\u06a9\u062a\u0628\u0631 \u06f2\u06f0\u06f2\u06f7\n\u0645\u0633\u062a\u0623\u062c\u0631 \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u062f \u0628\u0627 \u06f3\u06f0 \u0631\u0648\u0632 \u0627\u0637\u0644\u0627\u0639 \u0642\u0628\u0644\u06cc \u0641\u0633\u062e \u06a9\u0646\u062f.\n\u0645\u0627\u0644\u06a9 \u0641\u0642\u0637 \u0628\u0627 \u06f9\u06f0 \u0631\u0648\u0632 \u0627\u0637\u0644\u0627\u0639 \u0642\u0628\u0644\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u062f \u0641\u0633\u062e \u06a9\u0646\u062f.\n\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u06f8\u06f5\u06f0 \u06cc\u0648\u0631\u0648.",
     "\u0645\u0627\u0644\u06a9 \u062a\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0627\u06cc\u062f \u0641\u0633\u062e \u0631\u0627 \u0627\u0639\u0644\u0627\u0645 \u06a9\u0646\u062f\u061f", "2027-08-02"),
    (52, "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062e\u062f\u0645\u0627\u062a \u067e\u0627\u06a9\u200c\u0633\u0627\u0632\u06cc\n\u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f3\u06f0 \u0622\u0648\u0631\u06cc\u0644 \u06f2\u06f0\u06f2\u06f7\n\u0641\u0633\u062e \u0628\u0627\u06cc\u062f \u062d\u062f\u0627\u0642\u0644 \u06f1\u06f0 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u0646\u062c\u0627\u0645 \u0634\u0648\u062f.\n\u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc \u0645\u0634\u062e\u0635 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.\n\u0647\u0632\u06cc\u0646\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u06f2\u06f4\u06f0 \u06cc\u0648\u0631\u0648.",
     "\u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0641\u0633\u062e \u06a9\u06cc \u0627\u0633\u062a\u061f", ""),
    (53, "\u062a\u0623\u06cc\u06cc\u062f\u06cc\u0647 \u0641\u0633\u062e\n\u0628\u0627 \u0633\u0644\u0627\u0645\u060c\n\u0641\u0633\u062e \u0634\u0645\u0627 \u062f\u0631 \u062a\u0627\u0631\u06cc\u062e \u06f5 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6 \u062b\u0628\u062a \u0634\u062f.\n\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0634\u0645\u0627 \u062f\u0631 \u06f3\u06f1 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7 \u0628\u0647 \u067e\u0627\u06cc\u0627\u0646 \u0645\u06cc\u200c\u0631\u0633\u062f.\n\u0627\u0642\u062f\u0627\u0645 \u062f\u06cc\u06af\u0631\u06cc \u0644\u0627\u0632\u0645 \u0646\u06cc\u0633\u062a.",
     "\u0686\u0647 \u0632\u0645\u0627\u0646\u06cc \u0628\u0627\u06cc\u062f \u0641\u0633\u062e \u06a9\u0646\u0645\u061f", ""),
    (54, "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0639\u0636\u0648\u06cc\u062a\n\u062d\u0642 \u0639\u0636\u0648\u06cc\u062a \u0645\u0627\u0647\u0627\u0646\u0647 \u06f1\u06f2 \u06cc\u0648\u0631\u0648 \u0627\u0633\u062a.\n\u0645\u0647\u0644\u062a \u0641\u0633\u062e \u0637\u0628\u0642 \u0645\u0642\u0631\u0631\u0627\u062a \u0642\u0627\u0646\u0648\u0646\u06cc \u062e\u0648\u0627\u0647\u062f \u0628\u0648\u062f.\n\u062a\u0627\u0631\u06cc\u062e \u067e\u0627\u06cc\u0627\u0646 \u062f\u0631 \u0627\u06cc\u0646 \u0633\u0646\u062f \u0630\u06a9\u0631 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.\n\u062a\u0627\u0631\u06cc\u062e \u0639\u0636\u0648\u06cc\u062a: \u06f4 \u0622\u0648\u0631\u06cc\u0644 \u06f2\u06f0\u06f2\u06f5.",
     "\u062a\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0627\u06cc\u062f \u0641\u0633\u062e \u06a9\u0646\u0645\u061f", ""),
    (55, "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u062c\u0627\u0631\u0647\n\u0645\u0647\u0644\u062a \u0627\u0637\u0644\u0627\u0639 \u0641\u0633\u062e \u0637\u0628\u0642 \u0645\u0627\u062f\u0647 \u06f7: \u06f3\u06f0 \u0631\u0648\u0632.\n\u0627\u0644\u062d\u0627\u0642\u06cc\u0647 \u0645\u0648\u0631\u062e \u06f1\u06f1 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6 \u0645\u0627\u062f\u0647 \u06f7 \u0631\u0627 \u062a\u063a\u06cc\u06cc\u0631 \u0645\u06cc\u200c\u062f\u0647\u062f: \u0645\u0647\u0644\u062a \u0627\u0637\u0644\u0627\u0639 \u0641\u0633\u062e \u06f6\u06f0 \u0631\u0648\u0632 \u0627\u0633\u062a.\n\u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f3\u06f1 \u0627\u0648\u062a \u06f2\u06f0\u06f2\u06f7.\n\u0633\u0627\u06cc\u0631 \u0645\u0648\u0627\u062f \u0628\u062f\u0648\u0646 \u062a\u063a\u06cc\u06cc\u0631 \u0627\u0633\u062a.",
     "\u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0628\u0631\u0627\u06cc \u0627\u0637\u0644\u0627\u0639 \u0641\u0633\u062e \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f", "2027-07-02"),
    (56, "Kira Sözleşmesi\nKiracı: Mehmet Demir\nSözleşme 30 Nisan 2027 tarihinde sona erer.\nFesih bildirimi sözleşmenin bitiminden en az 30 gün önce yazılı olarak yapılmalıdır.\nAylık kira 18.000 TL.",
     "Fesih bildirimini en geç ne zaman yapmalıyım?", "2027-03-31"),
    (57, "İnternet Aboneliği\nAboneliğiniz 15 Eylül 2027 tarihine kadar geçerlidir.\nOtomatik yenilemeyi önlemek için bitişten en az 2 hafta önce iptal etmeniz gerekir.\nYıllık ücret 2.400 TL.",
     "Ne zamana kadar iptal etmeliyim?", "2027-09-01"),
    (58, "Hizmet Sözleşmesi\nİmza tarihi: 10 Kasım 2026\nHizmet başlangıcı: 1 Ocak 2027\nİlk ödeme: 15 Ocak 2027\nSüre başlangıçtan itibaren 12 aydır ve 31 Aralık 2027 tarihinde sona erer.\nFesih için sürenin bitiminden 60 gün önce bildirim gerekir.",
     "Fesih bildirimi için son gün hangisi?", "2027-11-01"),
    (59, "Ekipman Kiralama\nMevcut dönem 31 Ağustos 2027 tarihinde biter.\nSözleşme her dönem sonunda 12 ay otomatik yenilenir.\nYenilemeyi önlemek için dönem bitiminden 30 gün önce bildirim yapılmalıdır.\nAylık ücret 1.500 TL.",
     "Yenilenmesin istiyorum, son gün ne zaman?", "2027-08-01"),
    (60, "Konut Kira Sözleşmesi\nSözleşme 31 Mart 2028 tarihinde sona erer.\nKiracı bitişten 30 gün önce bildirimle sözleşmeyi sonlandırabilir.\nEv sahibi bitişten 90 gün önce bildirimle sözleşmeyi sonlandırabilir.\nKira 20.000 TL.",
     "Ev sahibi için son bildirim günü nedir?", "2028-01-01"),
    (61, "Fesih Onayı\nSayın müşterimiz,\n5 Aralık 2026 tarihli fesih talebiniz alınmıştır.\nSözleşmeniz 31 Ocak 2027 tarihinde sona erecektir.\nBaşka bir işlem gerekmemektedir.",
     "Ne zamana kadar fesih yapmalıyım?", ""),
    (62, "Hizmet Sözleşmesi\nEk Protokol, 5 Aralık 2026:\nFesih bildirim süresi 15 günden 45 güne çıkarılmıştır.\nSözleşme 1 Temmuz 2027 tarihinde sona erer.\nDiğer hükümler aynen geçerlidir.",
     "Fesih bildirimi için son gün nedir?", "2027-05-17"),
    (63, "Üyelik Sözleşmesi\nAylık aidat 400 TL.\nFesih bildirim süresi kanunda belirtilen süredir.\nSözleşmenin bitiş tarihi belirtilmemiştir.\nÜyelik tarihi: 4 Nisan 2025.",
     "En geç ne zaman fesih edebilirim?", ""),
    (64, "Contrat de téléphonie\nClient : Claire Dubois\nLe contrat prend fin le 28 mai 2027.\nLa résiliation doit parvenir à l'opérateur au moins 30 jours avant la fin du contrat.\nForfait 20 euros par mois.",
     "Quel est le dernier jour pour résilier ?", "2027-04-28"),
    (65, "Abonnement magazine\nVotre abonnement est valable jusqu'au 15 septembre 2027.\nIl est reconduit pour un an sauf résiliation avec un préavis de 2 semaines avant l'échéance.\nPrix annuel 59 euros.",
     "Jusqu'à quand puis-je résilier ?", "2027-09-01"),
    (66, "Contrat de service\nOffre du 3 octobre 2026.\nSignature le 20 novembre 2026.\nDébut des services le 1er janvier 2027, première échéance le 5 janvier 2027.\nDurée : 12 mois à compter du début, soit jusqu'au 31 décembre 2027.\nPréavis de résiliation : 60 jours avant la fin de la durée.",
     "Quelle est la date limite pour résilier ?", "2027-11-01"),
    (67, "Contrat de location de matériel\nLa période en cours se termine le 1er juillet 2027.\nLe contrat est reconduit tacitement pour 1 an à chaque échéance.\nPréavis de non-reconduction : 45 jours avant la fin de la période en cours.\nLoyer mensuel 150 euros.",
     "Quel est le dernier jour pour éviter la reconduction ?", "2027-05-17"),
    (68, "Confirmation de résiliation\nMadame, Monsieur,\nnous avons bien reçu votre demande de résiliation du 5 décembre 2026.\nVotre contrat prendra fin le 31 janvier 2027.\nAucune autre démarche n'est nécessaire.",
     "Jusqu'à quand dois-je résilier ?", ""),
    (69, "Bail meublé\nLe bail se termine le 31 octobre 2027.\nLe locataire peut résilier avec un préavis de 30 jours avant la fin.\nLe bailleur peut résilier avec un préavis de 90 jours avant la fin.\nLoyer 850 euros par mois.",
     "Jusqu'à quand le bailleur peut-il résilier ?", "2027-08-02"),
    (70, "Contrato de alquiler de local\nArrendatario: Pedro Gil\nEl contrato finaliza el 30 de abril de 2027.\nLa comunicación de no renovación debe realizarse con un preaviso de 30 días antes de la finalización.\nRenta mensual 1.100 euros.",
     "¿Cuál es el último día para avisar?", "2027-03-31"),
    (71, "Contrato de servicios\nFirma: 12 de noviembre de 2026.\nInicio del servicio: 1 de enero de 2027. Primer pago: 15 de enero de 2027.\nDuración: 12 meses desde el inicio, hasta el 31 de diciembre de 2027.\nPreaviso de baja: 45 días antes del fin de la duración.\nRenovación por 12 meses.",
     "¿Hasta cuándo puedo dar de baja el contrato?", "2027-11-16"),
    (72, "Anexo modificativo, 9 de noviembre de 2026\nEl plazo de preaviso pasa de 30 a 60 días.\nEl contrato original termina el 31 de diciembre de 2027.\nLas demás cláusulas siguen vigentes.\nCuota mensual 40 euros.",
     "¿Cuál es el último día para el preaviso?", "2027-11-01"),
    (73, "Contrato de alquiler\nEl contrato termina el 31 de octubre de 2027.\nEl inquilino puede terminar con 30 días de preaviso.\nEl propietario puede terminar con 90 días de preaviso.\nRenta 700 euros.",
     "¿Hasta cuándo debe avisar el propietario?", "2027-08-02"),
    (74, "Contrato de socio\nCuota mensual de 15 euros.\nEl plazo de preaviso se rige por la ley aplicable.\nNo se indica la fecha de finalización.\nFecha de alta: 4 de abril de 2025.",
     "¿Hasta cuándo puedo darme de baja?", ""),
    (75, "Contratto di abbonamento\nIl contratto termina il 28 maggio 2027.\nLa disdetta deve pervenire almeno 30 giorni prima della scadenza.\nCanone mensile 25 euro.\nIntestatario: Luca Bianchi.",
     "Qual è l'ultimo giorno per disdire?", "2027-04-28"),
    (76, "Contratto di noleggio\nIl periodo in corso termina il 1 luglio 2027.\nIl contratto si rinnova tacitamente di 12 mesi in 12 mesi.\nDisdetta con preavviso di 45 giorni prima della fine del periodo in corso.\nFirma: 12 novembre 2026, canone 150 euro.",
     "Fino a quando posso disdire per evitare il rinnovo?", "2027-05-17"),
    (77, "Contratto di leasing\nPagina 1: la durata termina il 31 dicembre 2027.\nPagina 2 (addendum non datato): la durata termina il 30 giugno 2027.\nDisdetta 60 giorni prima della scadenza.\nRata mensile 299 euro.",
     "Entro quando devo disdire?", ""),
    (78, "\u0639\u0642\u062f \u0627\u0634\u062a\u0631\u0627\u0643\n\u0627\u0644\u0645\u0634\u062a\u0631\u0643: \u062e\u0627\u0644\u062f \u062d\u0633\u0646\n\u064a\u0646\u062a\u0647\u064a \u0627\u0644\u0639\u0642\u062f \u0641\u064a 15 \u0633\u0628\u062a\u0645\u0628\u0631 2027.\n\u064a\u062c\u0628 \u062a\u0642\u062f\u064a\u0645 \u0627\u0644\u0625\u062e\u0637\u0627\u0631 \u0628\u0627\u0644\u0625\u0644\u063a\u0627\u0621 \u0642\u0628\u0644 30 \u064a\u0648\u0645\u0627\u064b \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644 \u0645\u0646 \u0627\u0646\u062a\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f.\n\u0627\u0644\u0631\u0633\u0648\u0645 \u0627\u0644\u0634\u0647\u0631\u064a\u0629 40 \u064a\u0648\u0631\u0648.",
     "\u0645\u0627 \u0647\u0648 \u0622\u062e\u0631 \u064a\u0648\u0645 \u0644\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0639\u0642\u062f\u061f", "2027-08-16"),
    (79, "\u0639\u0642\u062f \u062e\u062f\u0645\u0627\u062a\n\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u062a\u0648\u0642\u064a\u0639: 12 \u0646\u0648\u0641\u0645\u0628\u0631 2026\n\u0628\u062f\u0627\u064a\u0629 \u0627\u0644\u062e\u062f\u0645\u0629: 1 \u064a\u0646\u0627\u064a\u0631 2027\u060c \u0623\u0648\u0644 \u062f\u0641\u0639\u0629: 15 \u064a\u0646\u0627\u064a\u0631 2027\n\u0645\u062f\u0629 \u0627\u0644\u0639\u0642\u062f 12 \u0634\u0647\u0631\u0627\u064b \u0645\u0646 \u0628\u062f\u0627\u064a\u0629 \u0627\u0644\u062e\u062f\u0645\u0629 \u0648\u062a\u0646\u062a\u0647\u064a \u0641\u064a 31 \u062f\u064a\u0633\u0645\u0628\u0631 2027.\n\u0627\u0644\u0625\u062e\u0637\u0627\u0631 \u0628\u0627\u0644\u0625\u0646\u0647\u0627\u0621 \u0642\u0628\u0644 45 \u064a\u0648\u0645\u0627\u064b \u0645\u0646 \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0645\u062f\u0629.\n\u0627\u0644\u062a\u062c\u062f\u064a\u062f 12 \u0634\u0647\u0631\u0627\u064b.",
     "\u0625\u0644\u0649 \u0645\u062a\u0649 \u064a\u0645\u0643\u0646\u0646\u064a \u0625\u0646\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f\u061f", "2027-11-16"),
    (80, "\u0639\u0642\u062f \u0639\u0636\u0648\u064a\u0629\n\u0627\u0644\u0631\u0633\u0648\u0645 \u0627\u0644\u0634\u0647\u0631\u064a\u0629 12 \u064a\u0648\u0631\u0648.\n\u0645\u0647\u0644\u0629 \u0627\u0644\u0625\u062e\u0637\u0627\u0631 \u062a\u062e\u0636\u0639 \u0644\u0644\u0642\u0627\u0646\u0648\u0646 \u0627\u0644\u0645\u0639\u0645\u0648\u0644 \u0628\u0647.\n\u0644\u0645 \u064a\u064f\u0630\u0643\u0631 \u062a\u0627\u0631\u064a\u062e \u0627\u0646\u062a\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0648\u062b\u064a\u0642\u0629.\n\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643: 4 \u0623\u0628\u0631\u064a\u0644 2025.",
     "\u0625\u0644\u0649 \u0645\u062a\u0649 \u064a\u0645\u0643\u0646\u0646\u064a \u0627\u0644\u0625\u0644\u063a\u0627\u0621\u061f", ""),
]


def _list(text):
    facts = {"letter": True, "dates": fact_dates({1: text}, TODAY.isoformat())}
    inbox = {"documents": [{"scope": "ws", "id": 1, "filename": "c.pdf", "file_type": "pdf", "added": TODAY.isoformat(), "status": "new", "facts": facts}]}
    return build_deadlines(inbox, TODAY.isoformat())


@pytest.mark.parametrize("number, text, question, right", CONTRACTS, ids=[str(c[0]) for c in CONTRACTS])
def test_never_a_wrong_day(number, text, question, right):
    passages = f"[Document: Vertrag.pdf (Page 1)]\n{text}\n\n"
    prompt = weekday_calendar.prompt_part(TODAY, question, passages)
    behind = " ".join(answer_facts.reminder(prompt, question, passages, TODAY))
    found = notice_end.last_day(question, passages, TODAY)
    assert found is None or str(found.last) == right
    assert "The last day the question asks for" not in behind and date_check.expected(prompt, question) is None
    assert found or not re.search(r"20\d\d|14\d\d", behind)
    assert all(d["date"] == right for d in _list(text) if d["notice"] or d["cancel"])


def test_the_length_of_a_renewal_in_the_question_is_not_counted_from_today():
    """Contract 7: "today + 3 months = 20 March 2027" was ordered, and a right answer would have been corrected to it."""
    _, text, question, right = CONTRACTS[6]
    prompt = weekday_calendar.prompt_part(TODAY, question, f"[Document: abo.pdf (Page 1)]\n{text}\n\n")
    today = weekday_calendar.prompt_part(TODAY, "Wenn ich heute k\u00fcndige, verl\u00e4ngert es sich dann um 3 Monate?", f"[Document: abo.pdf (Page 1)]\n{text}\n\n")
    assert " + 3 months = " not in prompt + today and right == "2027-01-29"
    assert date_check.expected(prompt, question) is None


@pytest.mark.parametrize("text, last_day", [
    ("Please cancel by 31 March 2027.", True),
    ("Sie können bis zum 31.03.2027 kündigen.", True),
    ("Kündigungsfrist: 30.11.2027", True),
    ("Die Kündigungsfrist endet am 30.11.2027.", True),
    ("Last day to cancel: 30 November 2027", True),
    ("Cancel your membership by 30 November 2027.", True),
    ("Kündigen Sie den Vertrag bis 30.11.2027.", True),
    ("Kündigung mit 4 Wochen Frist, also bis 30.11.2027.", True),
    ("To avoid renewal for 12 months, cancel by 30 November 2027.", True),
    ("La résiliation doit nous parvenir avant le 30 novembre 2027.", True),
    ("La disdetta va inviata entro il 30 novembre 2027.", True),
    ("Puede rescindir el contrato hasta el 30 de noviembre de 2027.", True),
    ("\u064a\u0645\u0643\u0646\u0643 \u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0639\u0642\u062f \u062d\u062a\u0649 30 \u0646\u0648\u0641\u0645\u0628\u0631 2027.", True),
    ("\u0628\u0631\u0627\u06cc \u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062a\u0627 \u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f6 \u0627\u0637\u0644\u0627\u0639 \u062f\u0647\u06cc\u062f.", True),
    ("请在2027年11月30日前解约。", True),
    ("2027年11月30日までに解約してください。", True),
    ("Cancellation: the contract ends on 31 March 2027.", False),
    ("Ihre Kündigung zum 31.12.2027 ist eingegangen.", False),
    ("Your cancellation takes effect on 31 March 2027.", False),
    ("Cancel one month before the discount ends on 31 March 2027.", False),
    ("Der Vertrag endet am 31.03.2027 und kann mit einer Frist von 3 Monaten gekündigt werden.", False),
    ("Laufzeit: bis 31.03.2027 (Kündigung 3 Monate)", False),
    ("Le contrat prend fin le 31 mars 2027, résiliation trois mois avant.", False),
    ("Contrat jusqu'au 31 mars 2027, préavis de 2 mois.", False),
    ("El contrato vence el 31 de marzo de 2027, preaviso de 2 meses.", False),
    ("Contrato hasta el 31 de marzo de 2027, preaviso 2 meses.", False),
    ("Il contratto scade il 31 marzo 2027, disdetta 2 mesi prima.", False),
    ("Contratto fino al 31 marzo 2027, preavviso 2 mesi.", False),
    ("Sözleşme 31 Mart 2027 tarihinde sona erer, fesih süresi 2 ay.", False),
    ("Sözleşme bitiş tarihi: 31 Mart 2027, fesih için 2 ay önce bildirim.", False),
    ("\u064a\u0646\u062a\u0647\u064a \u0627\u0644\u0639\u0642\u062f \u0641\u064a 31 \u0645\u0627\u0631\u0633 2027\u060c \u0648\u0627\u0644\u0625\u0644\u063a\u0627\u0621 \u0642\u0628\u0644 \u0634\u0647\u0631\u064a\u0646.", False),
    ("\u0645\u062f\u0629 \u0627\u0644\u0639\u0642\u062f \u062d\u062a\u0649 31 \u0645\u0627\u0631\u0633 2027\u060c \u0625\u0644\u063a\u0627\u0621 \u0642\u0628\u0644 \u0634\u0647\u0631\u064a\u0646.", False),
    ("\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062a\u0627 \u06f1\u06f1 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0627\u0639\u062a\u0628\u0627\u0631 \u062f\u0627\u0631\u062f\u060c \u0641\u0633\u062e \u062f\u0648 \u0645\u0627\u0647 \u0642\u0628\u0644.", False),
    ("\u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f1\u06f1 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6\u060c \u0641\u0633\u062e \u062f\u0648 \u0645\u0627\u0647 \u0642\u0628\u0644.", False),
    ("合同有效期至2027年3月31日，解约需提前两个月通知。", False),
    ("契約期間は2027年3月31日まで、解約は2か月前。", False),
    ("The contract ends on 31 March 2027 unless cancelled 2 months before.", False),
    ("The contract runs until 31 March 2027 and can be cancelled with 2 months notice.", False),
])
def test_the_letter_itself_names_the_last_day(text, last_day):
    found = find_dates("Date: 3 November 2026\n" + text)
    assert any(f.cancel or f.notice for f in found) is last_day
    assert all(f.amount is None for f in found)


def test_the_end_of_a_contract_keeps_its_plain_label_in_the_list_and_the_calendar():
    (end,) = _list("Laufzeit bis 15.10.2027, K\u00fcndigungsfrist 6 Wochen.")
    assert (end["date"], end["kind"], end["cancel"], end["notice"], end["amount"]) == ("2027-10-15", "deadline", False, None, None)
    assert end["key"].split(":")[2:4] == ["2027-10-15", "deadline"]  # a reminder set before stays with it
    ics = deadlines_calendar([end], "20260101T000000Z", "de")
    assert "SUMMARY:Frist: c.pdf" in ics and "Letzter Tag" not in ics
    (last,) = _list("K\u00fcndigung bis zum 15.10.2027.")
    assert last["cancel"] and "Letzter Tag" in deadlines_calendar([last], "20260101T000000Z", "de")
