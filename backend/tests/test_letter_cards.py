"""Cards without the date of the letter, its sender or its appointment (measured on a PC, 1 Dec 2026): a date that stands
alone between the address and the salutation, a time on the next line, appointments set for the reader in ten languages,
and what must not change: forms, delivery notes, statements, events, cancelled appointments. Two sets of invented letters;
the second was written after the rule and read once (8 of 10 dates at first, the rest at once)."""
import pytest

from app.services.facts_service import document_facts


def card(text):
    return document_facts({1: text}, "a.pdf")


def day(text):
    return (card(text)["date"] or {}).get("value")


def items(text):
    return [(d["value"], d["kind"], d["time"]) for d in card(text)["dates"]]


REPORTED = {
    'x1-en': "Brightwell Opticians\n12 Harbour Lane, Fernley FN3 2AB\nMs Ada Crane, 4 Mill Close, Fernley\n23 November 2026\nYour eye check\nDear Ms Crane,\nwe have booked your yearly eye check for Thursday, 10 December 2026, at 14:45, in room 2\non the first floor. Please bring your glasses.\nKind regards\nBrightwell Opticians\n",
    'x2-en': "Fernley Residents Association\n23 November 2026\nDear neighbours,\nthe hedge along the path will be cut in spring. Please let us know by 8 December 2026 whether you can help.\nOlive Marsh, secretary\n",
    'x2-de': "Hausgemeinschaft Lindenallee\nLindenallee 7, 12345 Musterstadt\n23. November 2026\nLiebe Nachbarinnen und Nachbarn,\ndie Hecke wird im Fr\u00fchjahr geschnitten. Bitte teilen Sie uns bis zum 8. Dezember\n2026 schriftlich mit, ob Sie helfen k\u00f6nnen.\nMit freundlichen Gr\u00fc\u00dfen\n",
    'x2-fa': "\u0647\u06cc\u0626\u062a \u0633\u0627\u06a9\u0646\u0627\u0646 \u06a9\u0648\u0686\u0654\u0647 \u0633\u0628\u0632\n\u06f2 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5\n\u0647\u0645\u0633\u0627\u06cc\u06af\u0627\u0646 \u06af\u0631\u0627\u0645\u06cc\u060c\n\u067e\u0631\u0686\u06cc\u0646 \u062f\u0631 \u0628\u0647\u0627\u0631 \u06a9\u0648\u062a\u0627\u0647 \u0645\u06cc\u200c\u0634\u0648\u062f. \u0644\u0637\u0641\u0627\u064b \u062a\u0627 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0628\u0647 \u0645\u0627 \u062e\u0628\u0631 \u062f\u0647\u06cc\u062f \u06a9\u0647 \u0622\u06cc\u0627 \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u06a9\u0645\u06a9 \u06a9\u0646\u06cc\u062f.\n",
    'x3-en': "Fernley Housing\n8 Station Road, Fernley FN1 1AA\n23 November 2026\nNotice: boiler check on 4 December cancelled\nDear tenants,\nthe boiler check planned for Friday, 4 December 2026, between 9:00 and 11:00 is cancelled. We will write to you with a new day.\n",
    'x1-de': "Augenpraxis am Markt\nMarktplatz 3, 12345 Musterstadt\nFrau Ada Kranich, M\u00fchlweg 4, 12345 Musterstadt\n23. November 2026\nIhre Augenuntersuchung\nSehr geehrte Frau Kranich,\nwir haben Ihre j\u00e4hrliche Augenuntersuchung f\u00fcr Donnerstag, den 10. Dezember 2026, um\n14:45 Uhr in Raum 2 im ersten Stock eingetragen. Bitte bringen Sie Ihre Brille mit.\n",
    'x1-fa': "\u062f\u0631\u0645\u0627\u0646\u06af\u0627\u0647 \u0686\u0634\u0645 \u0631\u0648\u0634\u0646\u0627\n\u062e\u0627\u0646\u0645 \u0622\u062f\u0627 \u062f\u0631\u0646\u0627\u060c \u062e\u06cc\u0627\u0628\u0627\u0646 \u0622\u0633\u06cc\u0627\u0628\u060c \u067e\u0644\u0627\u06a9 \u06f4\n\u06f2 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5\n\u062e\u0627\u0646\u0645 \u062f\u0631\u0646\u0627\u06cc \u06af\u0631\u0627\u0645\u06cc\u060c\n\u0645\u0639\u0627\u06cc\u0646\u0647\u0654 \u0633\u0627\u0644\u0627\u0646\u0647\u0654 \u0686\u0634\u0645 \u0634\u0645\u0627 \u0628\u0631\u0627\u06cc \u067e\u0646\u062c\u200c\u0634\u0646\u0628\u0647 \u06f1\u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f4:\u06f4\u06f5 \u062f\u0631 \u0627\u062a\u0627\u0642 \u06f2 \u0637\u0628\u0642\u0647\u0654 \u0627\u0648\u0644 \u062b\u0628\u062a \u0634\u062f\u0647 \u0627\u0633\u062a.\n",
}
SENDER = {
    'x1-en': "Brightwell Opticians",
    'x2-en': "Fernley Residents Association",
    'x2-de': "Hausgemeinschaft Lindenallee",
    'x2-fa': "\u0647\u06cc\u0626\u062a \u0633\u0627\u06a9\u0646\u0627\u0646 \u06a9\u0648\u0686\u0654\u0647 \u0633\u0628\u0632",
    'x3-en': "Fernley Housing",
    'x1-de': "Augenpraxis am Markt",
    'x1-fa': "\u062f\u0631\u0645\u0627\u0646\u06af\u0627\u0647 \u0686\u0634\u0645 \u0631\u0648\u0634\u0646\u0627",
}
MORE = [
    ("\u00d3ptica Clara\nCalle Mayor 5, 99000 Villejemplo\n23 de noviembre de 2026\nEstimada se\u00f1ora Grulla:\nhemos reservado su revisi\u00f3n anual de la vista para el jueves, 10 de diciembre de 2026, a las 14:45, en la sala 2.\n", '2026-11-23', '2026-12-10', '14:45'),
    ("Optique Claire\n5 rue des Moulins, 99000 Villexemple\n23 novembre 2026\nMadame Grue,\nnous avons r\u00e9serv\u00e9 votre contr\u00f4le annuel de la vue pour le jeudi 10 d\u00e9cembre 2026 \u00e0 14h45, salle 2.\n", '2026-11-23', '2026-12-10', '14:45'),
    ("Ottica Chiara\nVia Mulino 5, 99000 Esempiopoli\n23 novembre 2026\nGentile signora Gru,\nabbiamo fissato il suo controllo annuale della vista per gioved\u00ec 10 dicembre 2026, alle ore 14:45, sala 2.\n", '2026-11-23', '2026-12-10', '14:45'),
    ("Berrak Optik\nDe\u011firmen Sok. No: 5 \u00d6rnek\u015fehir\n23 Kas\u0131m 2026\nSay\u0131n Ada Turna,\ny\u0131ll\u0131k g\u00f6z kontrol\u00fcn\u00fcz 10 Aral\u0131k 2026 Per\u015fembe g\u00fcn\u00fc saat 14:45 i\u00e7in kaydedildi.\n", '2026-11-23', '2026-12-10', '14:45'),
    ("\u0639\u064a\u0627\u062f\u0629 \u0627\u0644\u0639\u064a\u0648\u0646 \u0627\u0644\u0648\u0627\u0636\u062d\u0629\n\u0634\u0627\u0631\u0639 \u0627\u0644\u0637\u0627\u062d\u0648\u0646\u0629 5\n23 \u0646\u0648\u0641\u0645\u0628\u0631 2026\n\u0627\u0644\u0633\u064a\u062f\u0629 \u0622\u062f\u0627 \u0627\u0644\u0645\u062d\u062a\u0631\u0645\u0629\u060c\n\u062a\u0645 \u062d\u062c\u0632 \u0627\u0644\u0641\u062d\u0635 \u0627\u0644\u0633\u0646\u0648\u064a \u0644\u0644\u0639\u064a\u0646 \u064a\u0648\u0645 \u0627\u0644\u062e\u0645\u064a\u0633 10 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 14:45 \u0641\u064a \u0627\u0644\u063a\u0631\u0641\u0629 2.\n", '2026-11-23', '2026-12-10', '14:45'),
    ("\u660e\u89c6\u773c\u79d1\u8bca\u6240\n\u793a\u4f8b\u5e02\u78e8\u574a\u8def5\u53f7\n2026\u5e7411\u670823\u65e5\n\u5c0a\u656c\u7684\u9e64\u5973\u58eb\uff1a\n\u60a8\u7684\u5e74\u5ea6\u773c\u79d1\u68c0\u67e5\u5b89\u6392\u57282026\u5e7412\u670810\u65e5\u661f\u671f\u56db14:45\uff0c2\u53f7\u623f\u95f4\u3002\n", '2026-11-23', '2026-12-10', '14:45'),
    ("\u3042\u304b\u308a\u773c\u79d1\n\u3012000-0000 \u4f8b\u5e02\u6c34\u8eca\u753a5\n2026\u5e7411\u670823\u65e5\n\u9db4\u69d8\n\u5e74\u306b\u4e00\u5ea6\u306e\u773c\u79d1\u691c\u67fb\u30922026\u5e7412\u670810\u65e5\uff08\u6728\uff0914\u664245\u5206\u306b\u627f\u308a\u307e\u3057\u305f\u30022\u53f7\u5ba4\u3078\u304a\u8d8a\u3057\u304f\u3060\u3055\u3044\u3002\n", '2026-11-23', '2026-12-10', '14:45'),
    ("Augenpraxis am Markt\nMarktplatz 3, 12345 Musterstadt\nMontag, 23. November 2026\nSehr geehrte Frau Kranich,\nder Schornsteinfeger kommt am 10.12.2026 um 14:45 Uhr zu Ihnen.\n", '2026-11-23', '2026-12-10', '14:45'),
    ("Fernley Housing\n8 Station Road\nFernley, 23 November 2026\nDear tenant,\nthe engineer will come on Thursday 10 December 2026 at 2.45 pm.\n", '2026-11-23', '2026-12-10', '14:45'),
    ("\u062f\u0631\u0645\u0627\u0646\u06af\u0627\u0647 \u0686\u0634\u0645 \u0631\u0648\u0634\u0646\u0627\n\u0646\u0645\u0648\u0646\u0647\u200c\u0634\u0647\u0631\u060c \u06f2 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5\n\u062e\u0627\u0646\u0645 \u062f\u0631\u0646\u0627\u06cc \u06af\u0631\u0627\u0645\u06cc\u060c\n\u0645\u0639\u0627\u06cc\u0646\u0647 \u0634\u0645\u0627 \u0628\u0631\u0627\u06cc \u067e\u0646\u062c\u200c\u0634\u0646\u0628\u0647 \u06f1\u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f4:\u06f4\u06f5 \u062b\u0628\u062a \u0634\u062f\u0647 \u0627\u0633\u062a.\n", '2026-11-23', '2026-12-10', '14:45'),
]
DATED = [
    ("Stadtbibliothek Musterstadt\nAm Ring 4\n12345 Musterstadt\n\nFrau\nAda Kranich\nM\u00fchlweg 4\n12345 Musterstadt\n\n2. Dezember 2026\n\nErinnerung an Ihre Ausleihen\n\nSehr geehrte Frau Kranich,\nbitte geben Sie die B\u00fccher bis zum 15. Dezember 2026 zur\u00fcck.\n", '2026-12-02'),
    ("Hillside Primary School\nSchool Lane, Fernley FN2 2BB\nTo all parents\nhead@hillside.example\n2 December 2026\nDear parents,\nthe school will close early on 18 December 2026.\n", '2026-12-02'),
    ("Cabinet dentaire des Remparts\n5 rue des Remparts\n99000 Villexemple\nMme Ada Grue\n12 rue du Moulin\n99000 Villexemple\nle 2 d\u00e9cembre 2026\nMadame,\nvotre dossier est complet.\n", '2026-12-02'),
    ("Comunidad de Propietarios Calle Sol 3\nCalle Sol 3, 99000 Villejemplo\n2 de diciembre de 2026\nEstimados vecinos:\nla junta ser\u00e1 en enero.\n", '2026-12-02'),
    ("Condominio Via Verde 8\nVia Verde 8, 99000 Esempiopoli\n2 dicembre 2026\nGentili condomini,\nl'ascensore sar\u00e0 controllato.\n", '2026-12-02'),
    ("Y\u0131ld\u0131z Apartman\u0131 Y\u00f6netimi\n2 Aral\u0131k 2026\nSay\u0131n kom\u015fular,\nmerdivenler temizlenecektir.\n", '2026-12-02'),
    ("\u0645\u062f\u0631\u0633\u0629 \u0627\u0644\u0645\u0633\u062a\u0642\u0628\u0644\n2 \u062f\u064a\u0633\u0645\u0628\u0631 2026\n\u0627\u0644\u0633\u0627\u062f\u0629 \u0623\u0648\u0644\u064a\u0627\u0621 \u0627\u0644\u0623\u0645\u0648\u0631 \u0627\u0644\u0645\u062d\u062a\u0631\u0645\u0648\u0646\u060c\n\u0633\u062a\u0628\u062f\u0623 \u0627\u0644\u0639\u0637\u0644\u0629 \u0642\u0631\u064a\u0628\u0627.\n", '2026-12-02'),
    ("\u793a\u4f8b\u5c0f\u5b66\n2026\u5e7412\u67082\u65e5\n\u5c0a\u656c\u7684\u5bb6\u957f\uff1a\n\u5b66\u6821\u5c06\u4e8e\u4e0b\u5468\u653e\u5047\u3002\n", '2026-12-02'),
    ("\u4f8b\u753a\u81ea\u6cbb\u4f1a\n2026\u5e7412\u67082\u65e5\n\u4f1a\u54e1\u5404\u4f4d\n\u5e74\u672b\u306e\u6e05\u6383\u306b\u3064\u3044\u3066\u304a\u77e5\u3089\u305b\u3057\u307e\u3059\u3002\n", '2026-12-02'),
    ("Harbour Housing Ltd\nUnit 4, Dock Road, Fernley FN4 4DD\nMr B Finch, 9 Mill Close, Fernley FN3 3CC\n2nd December 2026\nRe: your parking space\nDear Mr Finch,\nyour new space is number 14.\n", '2026-12-02'),
]
UNDATED = [
    "M\u00f6belhaus Holz\nRechnung\nLieferdatum\n20.11.2026\nF\u00e4lligkeitsdatum\n15.12.2026\nTisch 235,00 EUR\nBitte \u00fcberweisen Sie den Betrag p\u00fcnktlich auf unser Konto.\n",
    "Furniture House\nDelivery note\nDelivery\n20 November 2026\nTable 1\nChair 4\nPlease check the goods on arrival and tell us about damage.\n",
    "Antrag auf Wohngeld\nName\nAda Kranich\nGeburtsdatum\n23. November 1980\nUnterschrift\nBitte f\u00fcllen Sie alle Felder vollst\u00e4ndig aus.\n",
    "Invitation\nSummer party\n12 June 2027\nDear neighbours,\nplease tell us by 1 June 2027 whether you are coming.\n",
    "Fernley Residents Association\nSummer party\n12 June 2027\nDear neighbours,\nwe look forward to a long evening in the garden with all of you.\n",
    "Termine 2027\n12. Januar 2027\n9. Februar 2027\n9. M\u00e4rz 2027\nAlle Treffen beginnen um 19 Uhr im Saal des Gemeindehauses.\n",
    "Zahlbar bis\n15. Dezember 2026\nStadtwerke Musterstadt\nVielen Dank, dass Sie Ihre Rechnung immer p\u00fcnktlich bezahlen.\n",
    "Offer valid until\n31 December 2026\nFernley Housing\nAll prices include value added tax and delivery to your home.\n",
    "Bank statement\nPosted\n20 November 2026\nCard payment 12.00 GBP\n21 November 2026\nCard payment 8.00 GBP\nThe balance of your account is shown on the next page.\n",
    "Mietvertrag\nzwischen Kranich Hausverwaltung und Ada Crane\nMietbeginn\n1. Januar 2027\nDie Miete ist monatlich im Voraus zu zahlen, sp\u00e4testens am dritten Werktag.\n",
    "Contrat de location\nDate de d\u00e9but\n1er janvier 2027\nLe loyer est payable d'avance, au plus tard le troisi\u00e8me jour du mois.\n",
    "Bolet\u00edn de la asociaci\u00f3n\nPr\u00f3xima reuni\u00f3n\n12 de enero de 2027\nEstimados vecinos,\nles esperamos a todos en la sala del ayuntamiento.\n",
    "Konsert Bileti\nOrkestra \u00d6rnek\n12 Haziran 2027\nKap\u0131lar saat 19:00'da a\u00e7\u0131l\u0131r, l\u00fctfen biletinizi yan\u0131n\u0131zda getiriniz.\n",
    "2026\u5e74\u5b66\u6821\u884c\u4e8b\n\u904b\u52d5\u4f1a\n2026\u5e7410\u670810\u65e5\n\u4fdd\u8b77\u8005\u306e\u7686\u69d8\u306b\u306f\u5f53\u65e5\u306e\u3054\u5354\u529b\u3092\u304a\u9858\u3044\u3044\u305f\u3057\u307e\u3059\u3002\n",
    "Lebenslauf\nAda Kranich\n23. November 1980\nIch habe viele Jahre in der Verwaltung gearbeitet und suche eine neue Aufgabe.\n",
    "Hausverwaltung Kranich GmbH\nAbrechnung\nZeitraum\n01.01.2025\n31.12.2025\nNachzahlung 120,00 EUR\nSehr geehrte Frau Crane, bitte \u00fcberweisen Sie den Betrag.\n",
    "Lieferschein\nM\u00f6bel Holz GmbH\nIndustriestr. 4\nLiefertermin: 4. Dezember 2026\nTisch, Stuhl\n",
    "Anmeldung Sommerlager\nName\nVorname\nGeburtstag\n2. Mai 2015\nSehr geehrte Eltern, bitte f\u00fcllen Sie alles aus.\n",
    "Fernley Library News\nReading day\n12 June 2027\nDear friends,\nwe hope to see you all.\n",
    "Concert ticket\nFernley Town Hall\nRow 4 Seat 12\n12 June 2027\nDoors open at 19:00. Please keep this ticket.\n",
    "Programme du cin\u00e9ma\nAssociation Cin\u00e9-Village\nFilm du mois\n12 janvier 2027\nChers amis, venez nombreux.\n",
    "Garantieschein\nGer\u00e4t Nr. 4711\nKaufdatum\n2. Dezember 2026\nGarantie bis 2028.\n",
    "Estado de cuenta\nBanco Claro\nCalle Mayor 5\n20 de noviembre de 2026\nCompra 12,00 EUR\n21 de noviembre de 2026\nCompra 8,00 EUR\n",
    "Assemblea\nCondominio Via Verde\nSeconda convocazione\n12 gennaio 2027\nGentili condomini, vi aspettiamo.\n",
    "Do\u011fum g\u00fcn\u00fc daveti\nAda 7 ya\u015f\u0131nda\n12 Haziran 2027\nSay\u0131n veliler, partimize bekliyoruz.\n",
    "Rezept\nPraxis Dr. Wei\u00df\nAda Kranich, geb.\n2. Mai 1980\nTabletten 2x t\u00e4glich\n",
    "\u4f1a\u8b70\u8cc7\u6599\n\u6b21\u56de\u958b\u50ac\n2027\u5e741\u670812\u65e5\n\u5404\u4f4d\u3001\u8cc7\u6599\u3092\u3054\u78ba\u8a8d\u304f\u3060\u3055\u3044\u3002\n",
    "\u6d3b\u52a8\u901a\u77e5\n\u665a\u4f1a\n2027\u5e741\u670812\u65e5\n\u5404\u4f4d\u540c\u5b66\uff0c\u6b22\u8fce\u53c2\u52a0\u3002\n",
    "Dear Ada,\nit was a lovely weekend.\n23 November 2026\nYours, Olive\n",
]
APPOINTMENTS = [
    ("Datum: 02.12.2026\nDer Heizungsmonteur kommt am Dienstag, den 15. Dezember 2026, zwischen 9:00 und 11:00 Uhr.\n", '2026-12-15', '09:00'),
    ("Date: 2 December 2026\nYour hearing test has been arranged for 15 December 2026 at 9.30 am.\n", '2026-12-15', '09:30'),
    ("Date : 02/12/2026\nVotre examen est pr\u00e9vu le mardi 15 d\u00e9cembre 2026 \u00e0 9h30.\n", '2026-12-15', '09:30'),
    ("Fecha: 02/12/2026\nSu prueba est\u00e1 programada para el martes 15 de diciembre de 2026 a las 9:30.\n", '2026-12-15', '09:30'),
    ("Data: 02/12/2026\nIl suo esame \u00e8 fissato per marted\u00ec 15 dicembre 2026 alle ore 9:30.\n", '2026-12-15', '09:30'),
    ("Tarih: 02.12.2026\nTeknisyenimiz 15 Aral\u0131k 2026 Sal\u0131 g\u00fcn\u00fc saat 9:30'da gelecektir.\n", '2026-12-15', '09:30'),
    ("\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 02/12/2026\n\u062a\u0645 \u062a\u062d\u062f\u064a\u062f \u0627\u0644\u0641\u062d\u0635 \u0644\u0643\u0645 \u064a\u0648\u0645 15 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 9:30.\n", '2026-12-15', '09:30'),
    ("\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f1\u06f1\n\u0622\u0632\u0645\u0627\u06cc\u0634 \u0634\u0645\u0627 \u0628\u0631\u0627\u06cc \u0633\u0647\u200c\u0634\u0646\u0628\u0647 \u06f2\u06f4 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f9:\u06f3\u06f0 \u062a\u0639\u06cc\u06cc\u0646 \u0634\u062f.\n", '2026-12-15', '09:30'),
    ("\u65e5\u671f\uff1a2026\u5e7412\u67082\u65e5\n\u60a8\u7684\u68c0\u67e5\u9884\u5b9a\u4e8e2026\u5e7412\u670815\u65e5\uff08\u661f\u671f\u4e8c\uff09\u4e0b\u53482\u70b930\u5206\u3002\n", '2026-12-15', '14:30'),
    ("\u767a\u884c\u65e5\uff1a2026\u5e7412\u67082\u65e5\n\u304a\u5ba2\u69d8\u306e\u691c\u67fb\u30922026\u5e7412\u670815\u65e5\uff08\u706b\uff09\u5348\u5f8c2\u664230\u5206\u306b\u4e88\u5b9a\u3057\u3066\u304a\u308a\u307e\u3059\u3002\n", '2026-12-15', '14:30'),
]
NOTHING = [
    ("Fernley Housing\n8 Station Road, Fernley FN1 1AA\n23 November 2026\nNotice: boiler check on 4 December cancelled\nDear tenants,\nthe boiler check planned for Friday, 4 December 2026, between 9:00 and 11:00 is cancelled. We will write to you with a new day.\n", '2026-12-04'),
    ("Datum: 23.11.2026\nDer Termin am 4. Dezember 2026 um 10:00 Uhr wurde abgesagt.\n", '2026-12-04'),
    ("Datum: 23.11.2026\nDer Strom ist am 4. Dezember 2026 um 10:00 Uhr f\u00fcr eine Stunde abgeschaltet.\n", '2026-12-04'),
    ("Date: 23 November 2026\nOur office is closed on 24 December 2026 at 12:00 and opens again in January.\n", '2026-12-24'),
    ("Date: 23 November 2026\nThe parcel was handed over on 20 November 2026 at 10:30.\n", '2026-11-20'),
    ("Fecha: 23/11/2026\nLa visita del 4 de diciembre de 2026 a las 10:00 ha sido cancelada.\n", '2026-12-04'),
    ("Date : 23/11/2026\nLe rendez-vous du 4 d\u00e9cembre 2026 \u00e0 10h00 est annul\u00e9.\n", '2026-12-04'),
    ("Data: 23/11/2026\nL'appuntamento del 4 dicembre 2026 alle ore 10:00 \u00e8 annullato.\n", '2026-12-04'),
    ("Tarih: 23.11.2026\n4 Aral\u0131k 2026 saat 10:00 randevunuz iptal edilmi\u015ftir.\n", '2026-12-04'),
    ("\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67084\u65e510:00\u7684\u9884\u7ea6\u5df2\u53d6\u6d88\u3002\n", '2026-12-04'),
    ("\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67084\u65e510:00\u306e\u3054\u4e88\u7d04\u306f\u4e2d\u6b62\u3068\u306a\u308a\u307e\u3057\u305f\u3002\n", '2026-12-04'),
    ("\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u06f1\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0644\u063a\u0648 \u0634\u062f.\n", '2026-12-04'),
    ("\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 4 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00.\n", '2026-12-04'),
    ("Datum: 02.12.2026\nDas Konzert beginnt am 15. Dezember 2026 um 19:00 Uhr in der Stadthalle.\n", '2026-12-15'),
    ("Date: 2 December 2026\nThe shop is open on 15 December 2026 from 9:00 to 20:00.\n", '2026-12-15'),
    ("Date: 2 December 2026\nYour visit on 15 December 2026 at 9:30 has been cancelled.\n", '2026-12-15'),
    ("Datum: 02.12.2026\nIhr Termin am 15. Dezember 2026 um 9:30 Uhr f\u00e4llt leider aus.\n", '2026-12-15'),
    ("Fecha: 02/12/2026\nEl corte de agua ser\u00e1 el 15 de diciembre de 2026 a las 9:30.\n", '2026-12-15'),
    ("Date : 02/12/2026\nLe concert aura lieu le 15 d\u00e9cembre 2026 \u00e0 20h00.\n", '2026-12-15'),
]
MOVED = "Datum: 02.12.2026\nIhr Termin am 15. Dezember 2026 um 9:30 Uhr wird auf den 18. Dezember 2026 um 10:00 Uhr verschoben.\n"


@pytest.mark.parametrize("name", sorted(REPORTED))
def test_the_reported_letters_have_their_date_and_sender(name):
    facts = card(REPORTED[name])
    assert facts["letter"] and facts["date"]["value"] == "2026-11-23" and facts["sender"]["value"] == SENDER[name]
    expected = {"x1": [("2026-12-10", "appointment", "14:45")], "x2": [("2026-12-08", "deadline", None)], "x3": []}[name[:2]]
    assert items(REPORTED[name]) == expected


@pytest.mark.parametrize("text, written, when, time", MORE)
def test_the_same_forms_in_the_other_languages(text, written, when, time):
    assert day(text) == written and (when, "appointment", time) in items(text)


@pytest.mark.parametrize("text, written", DATED)
def test_a_date_alone_between_the_address_and_the_salutation_is_the_letters(text, written):
    assert day(text) == written


@pytest.mark.parametrize("text", UNDATED)
def test_a_date_alone_anywhere_else_is_not(text):
    assert day(text) is None


@pytest.mark.parametrize("text, when, time", APPOINTMENTS)
def test_an_appointment_set_for_the_reader(text, when, time):
    assert (when, "appointment", time) in items(text)


@pytest.mark.parametrize("text, when", NOTHING)
def test_a_cancelled_appointment_an_event_or_an_opening_time_is_none(text, when):
    assert not [i for i in items(text) if i[0] == when]


def test_a_moved_appointment_is_the_new_day():
    assert items(MOVED) == [("2026-12-18", "appointment", "10:00")]


def test_a_labelled_date_comes_first():
    text = REPORTED["x1-de"].replace("23. November 2026", "Datum: 22.11.2026\n23. November 2026")
    assert day(text) == "2026-11-22"


def test_a_place_of_two_dates_is_no_letter_date():
    text = REPORTED["x2-en"].replace("23 November 2026", "23 November 2026\n24 November 2026")
    assert day(text) is None


def test_a_date_on_the_second_page_does_not_come_from_its_table():
    assert (document_facts({1: "Fernley Housing\nYour statement\n", 2: "Posted\n20 November 2026\n12.00 GBP\n"}, "a.pdf")["date"]) is None


def test_a_time_with_a_point_and_pm():
    assert ("2026-12-15", "appointment", "14:45") in items("Date: 2 December 2026\nYour visit is booked for 15 December 2026 at 2.45 pm.\n")


def test_an_appointment_that_can_be_cancelled_stays():
    text = "Date: 2 December 2026\nYour visit is booked for 15 December 2026 at 9:30. It can be cancelled until the day before.\n"
    assert ("2026-12-15", "appointment", "09:30") in items(text)


# Cancelled and moved appointments, in ten languages, written before the rule (review of #298): (name, text, kept [(day,
# time, or None for a deadline)], days that must not be appointments). A lost appointment is worse than a shown one.
CANCELLED = [
    ("en-new-one", "Date: 23 November 2026\nYour appointment on 4 December 2026 at 9:00 is cancelled, your new appointment is on 8 December 2026 at 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("en-new-two", "Date: 23 November 2026\nYour appointment on 4 December 2026 at 9:00 has been cancelled. Your new appointment is on 8 December 2026 at 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("en-from-to", "Date: 23 November 2026\nYour appointment has been moved from 4 December 2026 at 9:00 to 8 December 2026 at 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("en-to-from", "Date: 23 November 2026\nYour appointment has been moved to 8 December 2026 at 10:00 (previously 4 December 2026 at 9:00).\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("en-on-to", "Date: 23 November 2026\nYour appointment on 4 December 2026 at 9:00 has been rescheduled to 8 December 2026 at 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("en-not", "Date: 23 November 2026\nYour appointment on 8 December 2026 at 10:00 is not cancelled.\n", [('2026-12-08', '10:00')], []),
    ("en-if", "Date: 23 November 2026\nIf your appointment on 8 December 2026 at 10:00 is cancelled, we will call you.\n", [('2026-12-08', '10:00')], []),
    ("en-other", "Date: 23 November 2026\nYour appointment on 8 December 2026 at 10:00 stays as planned, the course afterwards is cancelled.\n", [('2026-12-08', '10:00')], []),
    ("en-other2", "Date: 23 November 2026\nThe course is cancelled, but your appointment on 8 December 2026 at 10:00 takes place.\n", [('2026-12-08', '10:00')], []),
    ("en-only", "Date: 23 November 2026\nYour appointment on 4 December 2026 at 9:00 is cancelled.\n", [], ['2026-12-04']),
    ("en-deadline", "Date: 23 November 2026\nPlease pay the invoice of 20.00 GBP by 4 December 2026, the payment by card is cancelled.\n", [('2026-12-04', None)], []),
    ("de-new-one", "Datum: 23.11.2026\nIhr Termin am 4. Dezember 2026 um 9:00 Uhr ist abgesagt, Ihr neuer Termin ist am 8. Dezember 2026 um 10:00 Uhr.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("de-new-two", "Datum: 23.11.2026\nIhr Termin am 4. Dezember 2026 um 9:00 Uhr wurde abgesagt. Der neue Termin ist am 8. Dezember 2026 um 10:00 Uhr.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("de-from-to", "Datum: 23.11.2026\nIhr Termin wurde vom 4. Dezember 2026 um 9:00 Uhr auf den 8. Dezember 2026 um 10:00 Uhr verschoben.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("de-to-from", "Datum: 23.11.2026\nIhr Termin wird auf den 8. Dezember 2026 um 10:00 Uhr statt 4. Dezember 2026 um 9:00 Uhr verlegt.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("de-on-to", "Datum: 23.11.2026\nIhr Termin am 4. Dezember 2026 um 9:00 Uhr wird auf den 8. Dezember 2026 um 10:00 Uhr verlegt.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("de-not", "Datum: 23.11.2026\nIhr Termin am 8. Dezember 2026 um 10:00 Uhr ist nicht abgesagt.\n", [('2026-12-08', '10:00')], []),
    ("de-if", "Datum: 23.11.2026\nWenn Ihr Termin am 8. Dezember 2026 um 10:00 Uhr abgesagt wird, rufen wir Sie an.\n", [('2026-12-08', '10:00')], []),
    ("de-other", "Datum: 23.11.2026\nIhr Termin am 8. Dezember 2026 um 10:00 Uhr bleibt, die Besprechung danach f\u00e4llt aus.\n", [('2026-12-08', '10:00')], []),
    ("de-other2", "Datum: 23.11.2026\nDer Kurs ist abgesagt, Ihr Termin am 8. Dezember 2026 um 10:00 Uhr findet aber statt.\n", [('2026-12-08', '10:00')], []),
    ("de-only", "Datum: 23.11.2026\nIhr Termin am 4. Dezember 2026 um 9:00 Uhr f\u00e4llt leider aus.\n", [], ['2026-12-04']),
    ("de-only2", "Datum: 23.11.2026\nWir m\u00fcssen Ihren Termin am 4. Dezember 2026 um 9:00 Uhr leider absagen.\n", [], ['2026-12-04']),
    ("de-deadline", "Datum: 23.11.2026\nBitte zahlen Sie 20,00 EUR bis zum 4. Dezember 2026, die Mahnung ist abgesagt.\n", [('2026-12-04', None)], []),
    ("fr-new-one", "Date : 23/11/2026\nVotre rendez-vous du 4 d\u00e9cembre 2026 \u00e0 9h00 est annul\u00e9, votre nouveau rendez-vous est le 8 d\u00e9cembre 2026 \u00e0 10h00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fr-new-two", "Date : 23/11/2026\nVotre rendez-vous du 4 d\u00e9cembre 2026 \u00e0 9h00 a \u00e9t\u00e9 annul\u00e9. Le nouveau rendez-vous est le 8 d\u00e9cembre 2026 \u00e0 10h00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fr-from-to", "Date : 23/11/2026\nVotre rendez-vous est report\u00e9 du 4 d\u00e9cembre 2026 \u00e0 9h00 au 8 d\u00e9cembre 2026 \u00e0 10h00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fr-to-from", "Date : 23/11/2026\nVotre rendez-vous est report\u00e9 au 8 d\u00e9cembre 2026 \u00e0 10h00 au lieu du 4 d\u00e9cembre 2026 \u00e0 9h00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fr-on-to", "Date : 23/11/2026\nVotre rendez-vous du 4 d\u00e9cembre 2026 \u00e0 9h00 est d\u00e9plac\u00e9 au 8 d\u00e9cembre 2026 \u00e0 10h00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fr-not", "Date : 23/11/2026\nVotre rendez-vous du 8 d\u00e9cembre 2026 \u00e0 10h00 n'est pas annul\u00e9.\n", [('2026-12-08', '10:00')], []),
    ("fr-if", "Date : 23/11/2026\nSi votre rendez-vous du 8 d\u00e9cembre 2026 \u00e0 10h00 est annul\u00e9, nous vous appellerons.\n", [('2026-12-08', '10:00')], []),
    ("fr-other", "Date : 23/11/2026\nVotre rendez-vous du 8 d\u00e9cembre 2026 \u00e0 10h00 est maintenu, le cours suivant est annul\u00e9.\n", [('2026-12-08', '10:00')], []),
    ("fr-other2", "Date : 23/11/2026\nLe cours est annul\u00e9, mais votre rendez-vous du 8 d\u00e9cembre 2026 \u00e0 10h00 a lieu.\n", [('2026-12-08', '10:00')], []),
    ("fr-only", "Date : 23/11/2026\nVotre rendez-vous du 4 d\u00e9cembre 2026 \u00e0 9h00 est annul\u00e9.\n", [], ['2026-12-04']),
    ("fr-deadline", "Date : 23/11/2026\nMerci de payer 20,00 EUR avant le 4 d\u00e9cembre 2026, le pr\u00e9l\u00e8vement est annul\u00e9.\n", [('2026-12-04', None)], []),
    ("es-new-one", "Fecha: 23/11/2026\nSu cita del 4 de diciembre de 2026 a las 9:00 ha sido cancelada, su nueva cita es el 8 de diciembre de 2026 a las 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("es-new-two", "Fecha: 23/11/2026\nSu cita del 4 de diciembre de 2026 a las 9:00 ha sido cancelada. La nueva cita es el 8 de diciembre de 2026 a las 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("es-from-to", "Fecha: 23/11/2026\nSu cita ha sido trasladada del 4 de diciembre de 2026 a las 9:00 al 8 de diciembre de 2026 a las 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("es-to-from", "Fecha: 23/11/2026\nSu cita ha sido aplazada al 8 de diciembre de 2026 a las 10:00 en lugar del 4 de diciembre de 2026 a las 9:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("es-on-to", "Fecha: 23/11/2026\nSu cita del 4 de diciembre de 2026 a las 9:00 ha sido aplazada al 8 de diciembre de 2026 a las 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("es-not", "Fecha: 23/11/2026\nSu cita del 8 de diciembre de 2026 a las 10:00 no ha sido cancelada.\n", [('2026-12-08', '10:00')], []),
    ("es-if", "Fecha: 23/11/2026\nSi su cita del 8 de diciembre de 2026 a las 10:00 es cancelada, le llamaremos.\n", [('2026-12-08', '10:00')], []),
    ("es-other", "Fecha: 23/11/2026\nSu cita del 8 de diciembre de 2026 a las 10:00 se mantiene, el curso posterior ha sido cancelado.\n", [('2026-12-08', '10:00')], []),
    ("es-other2", "Fecha: 23/11/2026\nEl curso ha sido cancelado, pero su cita del 8 de diciembre de 2026 a las 10:00 sigue en pie.\n", [('2026-12-08', '10:00')], []),
    ("es-only", "Fecha: 23/11/2026\nSu cita del 4 de diciembre de 2026 a las 9:00 ha sido cancelada.\n", [], ['2026-12-04']),
    ("es-deadline", "Fecha: 23/11/2026\nDebe pagar 20,00 EUR antes del 4 de diciembre de 2026, el cargo ha sido cancelado.\n", [('2026-12-04', None)], []),
    ("it-new-one", "Data: 23/11/2026\nIl suo appuntamento del 4 dicembre 2026 alle ore 9:00 \u00e8 annullato, il nuovo appuntamento \u00e8 l'8 dicembre 2026 alle ore 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("it-new-two", "Data: 23/11/2026\nIl suo appuntamento del 4 dicembre 2026 alle ore 9:00 \u00e8 stato annullato. Il nuovo appuntamento \u00e8 l'8 dicembre 2026 alle ore 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("it-from-to", "Data: 23/11/2026\nIl suo appuntamento \u00e8 spostato dal 4 dicembre 2026 alle ore 9:00 al 8 dicembre 2026 alle ore 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("it-to-from", "Data: 23/11/2026\nIl suo appuntamento \u00e8 rinviato al 8 dicembre 2026 alle ore 10:00 invece del 4 dicembre 2026 alle ore 9:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("it-on-to", "Data: 23/11/2026\nIl suo appuntamento del 4 dicembre 2026 alle ore 9:00 \u00e8 rinviato al 8 dicembre 2026 alle ore 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("it-not", "Data: 23/11/2026\nIl suo appuntamento del 8 dicembre 2026 alle ore 10:00 non \u00e8 annullato.\n", [('2026-12-08', '10:00')], []),
    ("it-if", "Data: 23/11/2026\nSe il suo appuntamento del 8 dicembre 2026 alle ore 10:00 \u00e8 annullato, la chiameremo.\n", [('2026-12-08', '10:00')], []),
    ("it-other", "Data: 23/11/2026\nIl suo appuntamento del 8 dicembre 2026 alle ore 10:00 resta confermato, il corso successivo \u00e8 annullato.\n", [('2026-12-08', '10:00')], []),
    ("it-other2", "Data: 23/11/2026\nIl corso \u00e8 annullato, ma il suo appuntamento del 8 dicembre 2026 alle ore 10:00 ha luogo.\n", [('2026-12-08', '10:00')], []),
    ("it-only", "Data: 23/11/2026\nIl suo appuntamento del 4 dicembre 2026 alle ore 9:00 \u00e8 annullato.\n", [], ['2026-12-04']),
    ("it-deadline", "Data: 23/11/2026\nDeve pagare 20,00 EUR entro il 4 dicembre 2026, l'addebito \u00e8 annullato.\n", [('2026-12-04', None)], []),
    ("tr-new-one", "Tarih: 23.11.2026\n4 Aral\u0131k 2026 saat 9:00 randevunuz iptal edilmi\u015ftir, yeni randevunuz 8 Aral\u0131k 2026 saat 10:00'dad\u0131r.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("tr-new-two", "Tarih: 23.11.2026\n4 Aral\u0131k 2026 saat 9:00 randevunuz iptal edilmi\u015ftir. Yeni randevunuz 8 Aral\u0131k 2026 saat 10:00'dad\u0131r.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("tr-from-to", "Tarih: 23.11.2026\nRandevunuz 4 Aral\u0131k 2026 saat 9:00'dan 8 Aral\u0131k 2026 saat 10:00'a ertelenmi\u015ftir.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("tr-to-from", "Tarih: 23.11.2026\nRandevunuz 8 Aral\u0131k 2026 saat 10:00'a ertelenmi\u015ftir (eski tarih 4 Aral\u0131k 2026 saat 9:00).\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("tr-on-to", "Tarih: 23.11.2026\n4 Aral\u0131k 2026 saat 9:00 randevunuz 8 Aral\u0131k 2026 saat 10:00'a ertelenmi\u015ftir.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("tr-not", "Tarih: 23.11.2026\n8 Aral\u0131k 2026 saat 10:00 randevunuz iptal edilmemi\u015ftir.\n", [('2026-12-08', '10:00')], []),
    ("tr-if", "Tarih: 23.11.2026\n8 Aral\u0131k 2026 saat 10:00 randevunuz iptal edilirse sizi arar\u0131z.\n", [('2026-12-08', '10:00')], []),
    ("tr-other", "Tarih: 23.11.2026\n8 Aral\u0131k 2026 saat 10:00 randevunuz ge\u00e7erlidir, sonraki kurs iptal edilmi\u015ftir.\n", [('2026-12-08', '10:00')], []),
    ("tr-other2", "Tarih: 23.11.2026\nKurs iptal edilmi\u015ftir, ancak 8 Aral\u0131k 2026 saat 10:00 randevunuz ge\u00e7erlidir.\n", [('2026-12-08', '10:00')], []),
    ("tr-only", "Tarih: 23.11.2026\n4 Aral\u0131k 2026 saat 9:00 randevunuz iptal edilmi\u015ftir.\n", [], ['2026-12-04']),
    ("tr-deadline", "Tarih: 23.11.2026\n20,00 TL'yi 4 Aral\u0131k 2026 tarihine kadar \u00f6deyiniz, otomatik \u00f6deme iptal edilmi\u015ftir.\n", [('2026-12-04', None)], []),
    ("ar-new-one", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 4 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 9:00\u060c \u0648\u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u0627\u0644\u062c\u062f\u064a\u062f \u064a\u0648\u0645 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("ar-new-two", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 4 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 9:00. \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u0627\u0644\u062c\u062f\u064a\u062f \u064a\u0648\u0645 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("ar-from-to", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u062a\u0645 \u062a\u0623\u062c\u064a\u0644 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u0645\u0646 4 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 9:00 \u0625\u0644\u0649 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("ar-to-from", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u062a\u0645 \u062a\u0623\u062c\u064a\u0644 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u0625\u0644\u0649 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00 \u0628\u062f\u0644\u0627 \u0645\u0646 4 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 9:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("ar-not", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u0644\u0645 \u064a\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00.\n", [('2026-12-08', '10:00')], []),
    ("ar-if", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u0625\u0630\u0627 \u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00 \u0641\u0633\u0646\u062a\u0635\u0644 \u0628\u0643\u0645.\n", [('2026-12-08', '10:00')], []),
    ("ar-other", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00 \u0642\u0627\u0626\u0645\u060c \u0648\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u062f\u0648\u0631\u0629 \u0627\u0644\u062a\u0627\u0644\u064a\u0629.\n", [('2026-12-08', '10:00')], []),
    ("ar-only", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 4 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 9:00.\n", [], ['2026-12-04']),
    ("ar-deadline", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u064a\u0631\u062c\u0649 \u0633\u062f\u0627\u062f 20 \u0631\u064a\u0627\u0644 \u0642\u0628\u0644 \u062a\u0627\u0631\u064a\u062e 4 \u062f\u064a\u0633\u0645\u0628\u0631 2026\u060c \u0648\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u062e\u0635\u0645.\n", [('2026-12-04', None)], []),
    ("fa-new-one", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u062f\u0631 \u06f1\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f9:\u06f0\u06f0 \u0644\u063a\u0648 \u0634\u062f\u060c \u0646\u0648\u0628\u062a \u062c\u062f\u06cc\u062f \u0634\u0645\u0627 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0627\u0633\u062a.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fa-new-two", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u062f\u0631 \u06f1\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f9:\u06f0\u06f0 \u0644\u063a\u0648 \u0634\u062f. \u0646\u0648\u0628\u062a \u062c\u062f\u06cc\u062f \u0634\u0645\u0627 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0627\u0633\u062a.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fa-from-to", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u0627\u0632 \u06f1\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f9:\u06f0\u06f0 \u0628\u0647 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0645\u0648\u06a9\u0648\u0644 \u0634\u062f.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fa-to-from", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u0628\u0647 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0628\u0647 \u062c\u0627\u06cc \u06f1\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f9:\u06f0\u06f0 \u0645\u0648\u06a9\u0648\u0644 \u0634\u062f.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("fa-not", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u062f\u0631 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0644\u063a\u0648 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.\n", [('2026-12-08', '10:00')], []),
    ("fa-if", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0627\u06af\u0631 \u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u062f\u0631 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0644\u063a\u0648 \u0634\u062f\u060c \u062a\u0645\u0627\u0633 \u0645\u06cc\u200c\u06af\u06cc\u0631\u06cc\u0645.\n", [('2026-12-08', '10:00')], []),
    ("fa-other", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u062f\u0631 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0628\u0631\u0642\u0631\u0627\u0631 \u0627\u0633\u062a\u060c \u06a9\u0644\u0627\u0633 \u0628\u0639\u062f\u06cc \u0644\u063a\u0648 \u0634\u062f.\n", [('2026-12-08', '10:00')], []),
    ("fa-only", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u062f\u0631 \u06f1\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f9:\u06f0\u06f0 \u0644\u063a\u0648 \u0634\u062f.\n", [], ['2026-12-04']),
    ("fa-deadline", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0644\u0637\u0641\u0627\u064b \u06f2\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 \u0631\u0627 \u062a\u0627 \u06f1\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f\u060c \u0628\u0631\u062f\u0627\u0634\u062a \u062e\u0648\u062f\u06a9\u0627\u0631 \u0644\u063a\u0648 \u0634\u062f.\n", [('2026-12-04', None)], []),
    ("zh-new-one", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a82026\u5e7412\u67084\u65e59:00\u7684\u9884\u7ea6\u5df2\u53d6\u6d88\uff0c\u65b0\u7684\u9884\u7ea6\u65f6\u95f4\u4e3a2026\u5e7412\u67088\u65e510:00\u3002\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("zh-new-two", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a82026\u5e7412\u67084\u65e59:00\u7684\u9884\u7ea6\u5df2\u53d6\u6d88\u3002\u65b0\u7684\u9884\u7ea6\u65f6\u95f4\u4e3a2026\u5e7412\u67088\u65e510:00\u3002\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("zh-from-to", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a8\u7684\u9884\u7ea6\u75312026\u5e7412\u67084\u65e59:00\u6539\u81f32026\u5e7412\u67088\u65e510:00\u3002\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("zh-to-from", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a8\u7684\u9884\u7ea6\u6539\u81f32026\u5e7412\u67088\u65e510:00\uff08\u539f\u5b9a2026\u5e7412\u67084\u65e59:00\uff09\u3002\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("zh-not", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a82026\u5e7412\u67088\u65e510:00\u7684\u9884\u7ea6\u6ca1\u6709\u53d6\u6d88\u3002\n", [('2026-12-08', '10:00')], []),
    ("zh-if", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u5982\u679c\u60a82026\u5e7412\u67088\u65e510:00\u7684\u9884\u7ea6\u5df2\u53d6\u6d88\uff0c\u6211\u4eec\u4f1a\u901a\u77e5\u60a8\u3002\n", [('2026-12-08', '10:00')], []),
    ("zh-other", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a82026\u5e7412\u67088\u65e510:00\u7684\u9884\u7ea6\u7167\u5e38\uff0c\u4e4b\u540e\u7684\u8bfe\u7a0b\u5df2\u53d6\u6d88\u3002\n", [('2026-12-08', '10:00')], []),
    ("zh-only", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a82026\u5e7412\u67084\u65e59:00\u7684\u9884\u7ea6\u5df2\u53d6\u6d88\u3002\n", [], ['2026-12-04']),
    ("zh-deadline", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u8bf7\u4e8e2026\u5e7412\u67084\u65e5\u524d\u4ed8\u6b3e20.00\u5143\uff0c\u81ea\u52a8\u6263\u6b3e\u5df2\u53d6\u6d88\u3002\n", [('2026-12-04', None)], []),
    ("ja-new-one", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67084\u65e59:00\u306e\u3054\u4e88\u7d04\u306f\u4e2d\u6b62\u3068\u306a\u308a\u307e\u3057\u305f\u3001\u65b0\u3057\u3044\u3054\u4e88\u7d04\u306f2026\u5e7412\u67088\u65e510:00\u3067\u3059\u3002\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("ja-new-two", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67084\u65e59:00\u306e\u3054\u4e88\u7d04\u306f\u4e2d\u6b62\u3068\u306a\u308a\u307e\u3057\u305f\u3002\u65b0\u3057\u3044\u3054\u4e88\u7d04\u306f2026\u5e7412\u67088\u65e510:00\u3067\u3059\u3002\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("ja-from-to", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n\u3054\u4e88\u7d04\u306f2026\u5e7412\u67084\u65e59:00\u304b\u30892026\u5e7412\u67088\u65e510:00\u306b\u5909\u66f4\u3068\u306a\u308a\u307e\u3057\u305f\u3002\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("ja-to-from", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n\u3054\u4e88\u7d04\u306f2026\u5e7412\u67088\u65e510:00\u306b\u5909\u66f4\u3068\u306a\u308a\u307e\u3057\u305f\uff08\u65e7\uff1a2026\u5e7412\u67084\u65e59:00\uff09\u3002\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("ja-not", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67088\u65e510:00\u306e\u3054\u4e88\u7d04\u306f\u4e2d\u6b62\u3067\u306f\u3042\u308a\u307e\u305b\u3093\u3002\n", [('2026-12-08', '10:00')], []),
    ("ja-if", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67088\u65e510:00\u306e\u3054\u4e88\u7d04\u304c\u4e2d\u6b62\u3068\u306a\u3063\u305f\u5834\u5408\u306f\u3054\u9023\u7d61\u3057\u307e\u3059\u3002\n", [('2026-12-08', '10:00')], []),
    ("ja-other", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67088\u65e510:00\u306e\u3054\u4e88\u7d04\u306f\u4e88\u5b9a\u3069\u304a\u308a\u3067\u3059\u3001\u305d\u306e\u5f8c\u306e\u8b1b\u5ea7\u306f\u4e2d\u6b62\u3068\u306a\u308a\u307e\u3057\u305f\u3002\n", [('2026-12-08', '10:00')], []),
    ("ja-only", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67084\u65e59:00\u306e\u3054\u4e88\u7d04\u306f\u4e2d\u6b62\u3068\u306a\u308a\u307e\u3057\u305f\u3002\n", [], ['2026-12-04']),
    ("ja-deadline", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67084\u65e5\u307e\u3067\u306b2,000\u5186\u3092\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3001\u53e3\u5ea7\u632f\u66ff\u306f\u4e2d\u6b62\u3068\u306a\u308a\u307e\u3057\u305f\u3002\n", [('2026-12-04', None)], []),
    ("en-second-a", "Date: 23 November 2026\nWe are sorry, but your appointment with Dr Finch on 4 December 2026 at 9:00 was cancelled by the clinic.\n", [], ['2026-12-04']),
    ("en-second-b", "Date: 23 November 2026\nInstead of 4 December 2026 at 9:00 your appointment is now on 8 December 2026 at 10:00.\n", [('2026-12-08', '10:00')], []),
    ("en-second-c", "Date: 23 November 2026\nYour appointment on 8 December 2026 at 10:00 takes place although the train line is cancelled.\n", [('2026-12-08', '10:00')], []),
    ("en-second-d", "Date: 23 November 2026\nPlease tell us if your appointment on 8 December 2026 at 10:00 has to be cancelled.\n", [('2026-12-08', '10:00')], []),
    ("en-second-e", "Date: 23 November 2026\nYour appointment on 8 December 2026 at 10:00 was never cancelled and you are expected.\n", [('2026-12-08', '10:00')], []),
    ("en-second-f", "Date: 23 November 2026\nWe had to cancel your appointment on 4 December 2026 at 9:00.\n", [], ['2026-12-04']),
    ("en-second-g", "Date: 23 November 2026\nYour appointment has been brought forward from 8 December 2026 at 10:00 to 4 December 2026 at 9:00.\n", [('2026-12-04', '09:00')], ['2026-12-08']),
    ("en-second-i", "Date: 23 November 2026\nYour appointment on 8 December 2026 at 10:00 stays. The one before it, at the dentist, has been moved to January.\n", [('2026-12-08', '10:00')], []),
    ("de-second-a", "Datum: 23.11.2026\nLeider entf\u00e4llt Ihr Termin am 4. Dezember 2026 um 9:00 Uhr wegen Krankheit.\n", [], []),
    ("de-second-b", "Datum: 23.11.2026\nStatt am 4. Dezember 2026 um 9:00 Uhr findet Ihr Termin nun am 8. Dezember 2026 um 10:00 Uhr statt.\n", [('2026-12-08', '10:00')], []),
    ("de-second-c", "Datum: 23.11.2026\nIhr Termin am 8. Dezember 2026 um 10:00 Uhr findet statt, obwohl der Bus ausf\u00e4llt.\n", [('2026-12-08', '10:00')], []),
    ("de-second-d", "Datum: 23.11.2026\nBitte sagen Sie uns, falls Ihr Termin am 8. Dezember 2026 um 10:00 Uhr abgesagt werden soll.\n", [('2026-12-08', '10:00')], []),
    ("de-second-e", "Datum: 23.11.2026\nIhr Termin am 8. Dezember 2026 um 10:00 Uhr wurde nie abgesagt.\n", [('2026-12-08', '10:00')], []),
    ("de-second-f", "Datum: 23.11.2026\nIhr Termin am 8. Dezember 2026 um 10:00 Uhr wird nicht verschoben.\n", [('2026-12-08', '10:00')], []),
    ("de-second-g", "Datum: 23.11.2026\nDer Termin am 4. Dezember 2026 um 9:00 Uhr kann nicht stattfinden. Als neuen Termin bieten wir Ihnen den 8. Dezember 2026 um 10:00 Uhr an.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("de-second-h", "Datum: 23.11.2026\nIhr Termin wird vom 8. Dezember 2026, 10:00 Uhr, auf den 4. Dezember 2026, 9:00 Uhr, vorgezogen.\n", [('2026-12-04', '09:00')], ['2026-12-08']),
    ("de-second-i", "Datum: 23.11.2026\nNur die Vorbesprechung wurde abgesagt; Ihr Termin am 8. Dezember 2026 um 10:00 Uhr bleibt bestehen.\n", [('2026-12-08', '10:00')], []),
    ("fr-second-a", "Date : 23/11/2026\nNous devons annuler votre rendez-vous du 4 d\u00e9cembre 2026 \u00e0 9h00.\n", [], ['2026-12-04']),
    ("fr-second-b", "Date : 23/11/2026\nVotre rendez-vous du 8 d\u00e9cembre 2026 \u00e0 10h00 n'a pas \u00e9t\u00e9 annul\u00e9.\n", [('2026-12-08', '10:00')], []),
    ("fr-second-c", "Date : 23/11/2026\nVotre rendez-vous est avanc\u00e9 du 8 d\u00e9cembre 2026 \u00e0 10h00 au 4 d\u00e9cembre 2026 \u00e0 9h00.\n", [('2026-12-04', '09:00')], ['2026-12-08']),
    ("fr-second-d", "Date : 23/11/2026\nLe rendez-vous du 4 d\u00e9cembre 2026 \u00e0 9h00 n'aura pas lieu. Nouveau rendez-vous : le 8 d\u00e9cembre 2026 \u00e0 10h00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("es-second-a", "Fecha: 23/11/2026\nDebemos cancelar su cita del 4 de diciembre de 2026 a las 9:00.\n", [], ['2026-12-04']),
    ("es-second-b", "Fecha: 23/11/2026\nSu cita del 8 de diciembre de 2026 a las 10:00 nunca ha sido cancelada.\n", [('2026-12-08', '10:00')], []),
    ("es-second-c", "Fecha: 23/11/2026\nEn lugar del 4 de diciembre de 2026 a las 9:00, su cita queda aplazada al 8 de diciembre de 2026 a las 10:00.\n", [('2026-12-08', '10:00')], ['2026-12-04']),
    ("it-second-a", "Data: 23/11/2026\nDobbiamo annullare il suo appuntamento del 4 dicembre 2026 alle ore 9:00.\n", [], ['2026-12-04']),
    ("it-second-b", "Data: 23/11/2026\nIl suo appuntamento del 8 dicembre 2026 alle ore 10:00 non \u00e8 stato annullato.\n", [('2026-12-08', '10:00')], []),
    ("it-second-c", "Data: 23/11/2026\nIl suo appuntamento \u00e8 anticipato dal 8 dicembre 2026 alle ore 10:00 al 4 dicembre 2026 alle ore 9:00.\n", [('2026-12-04', '09:00')], ['2026-12-08']),
    ("tr-second-a", "Tarih: 23.11.2026\nNe yaz\u0131k ki 4 Aral\u0131k 2026 saat 9:00 randevunuz iptal edildi.\n", [], ['2026-12-04']),
    ("tr-second-b", "Tarih: 23.11.2026\n8 Aral\u0131k 2026 saat 10:00 randevunuz ertelenmemi\u015ftir.\n", [('2026-12-08', '10:00')], []),
    ("tr-second-c", "Tarih: 23.11.2026\nRandevunuz 8 Aral\u0131k 2026 saat 10:00'dan 4 Aral\u0131k 2026 saat 9:00'a al\u0131nm\u0131\u015ft\u0131r.\n", [('2026-12-04', '09:00')], ['2026-12-08']),
    ("ar-second-a", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u0646\u0623\u0633\u0641 \u0644\u0625\u0628\u0644\u0627\u063a\u0643\u0645 \u0623\u0646\u0647 \u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 4 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 9:00.\n", [], ['2026-12-04']),
    ("ar-second-b", "\u0627\u0644\u062a\u0627\u0631\u064a\u062e: 23/11/2026\n\u0644\u0645 \u064a\u062a\u0645 \u062a\u0623\u062c\u064a\u0644 \u0645\u0648\u0639\u062f \u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u064a\u0648\u0645 8 \u062f\u064a\u0633\u0645\u0628\u0631 2026 \u0627\u0644\u0633\u0627\u0639\u0629 10:00.\n", [('2026-12-08', '10:00')], []),
    ("fa-second-b", "\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f0\u06f2\n\u0646\u0648\u0628\u062a \u0634\u0645\u0627 \u062f\u0631 \u06f1\u06f7 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f1\u06f0:\u06f0\u06f0 \u0644\u063a\u0648 \u0646\u0645\u06cc\u200c\u0634\u0648\u062f.\n", [('2026-12-08', '10:00')], []),
    ("zh-second-a", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u5f88\u62b1\u6b49\uff0c2026\u5e7412\u67084\u65e59:00\u7684\u9884\u7ea6\u5df2\u53d6\u6d88\u3002\n", [], ['2026-12-04']),
    ("zh-second-b", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a82026\u5e7412\u67088\u65e510:00\u7684\u9884\u7ea6\u5e76\u672a\u53d6\u6d88\uff0c\u8bf7\u6309\u65f6\u524d\u6765\u3002\n", [('2026-12-08', '10:00')], []),
    ("zh-second-c", "\u65e5\u671f\uff1a2026\u5e7411\u670823\u65e5\n\u60a8\u7684\u9884\u7ea6\u4ece2026\u5e7412\u67088\u65e510:00\u6539\u52302026\u5e7412\u67084\u65e59:00\u3002\n", [('2026-12-04', '09:00')], ['2026-12-08']),
    ("ja-second-a", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n\u7533\u3057\u8a33\u3054\u3056\u3044\u307e\u305b\u3093\u304c\u30012026\u5e7412\u67084\u65e59:00\u306e\u3054\u4e88\u7d04\u306f\u30ad\u30e3\u30f3\u30bb\u30eb\u3068\u306a\u308a\u307e\u3057\u305f\u3002\n", [], ['2026-12-04']),
    ("ja-second-b", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n2026\u5e7412\u67088\u65e510:00\u306e\u3054\u4e88\u7d04\u306b\u5909\u66f4\u306f\u3042\u308a\u307e\u305b\u3093\u3002\n", [('2026-12-08', '10:00')], []),
    ("ja-second-c", "\u767a\u884c\u65e5\uff1a2026\u5e7411\u670823\u65e5\n\u3054\u4e88\u7d04\u30922026\u5e7412\u67088\u65e510:00\u304b\u30892026\u5e7412\u67084\u65e59:00\u3078\u5909\u66f4\u3044\u305f\u3057\u307e\u3057\u305f\u3002\n", [('2026-12-04', '09:00')], ['2026-12-08']),
]


@pytest.mark.parametrize("name, text, kept, dropped", CANCELLED, ids=[c[0] for c in CANCELLED])
def test_cancelled_and_moved_appointments(name, text, kept, dropped):
    got = items(text)
    for when, time in kept:
        assert any(d == when and (k == "appointment" and t == time if time else k in ("deadline", "payment")) for d, k, t in got), got
    assert not [g for g in got if g[0] in dropped and g[1] == "appointment"], got


REVIEW = [
    ("Fernley Surgery\n1 High Street\nFernley FN1 2AB\nMs Lena Winter\n2 Lane\nFernley\n23 November 2026\nDear Ms Winter,\nYour appointment on 4 December 2026 is cancelled, your new appointment is on 8 December 2026 at 10:00.\n", '2026-12-08', '10:00'),
    ("Fernley Surgery\n1 High Street\nFernley FN1 2AB\nMs Lena Winter\n2 Lane\nFernley\n23 November 2026\nDear Ms Winter,\nBecause the appointment on 4 December 2026 was cancelled we have booked you for 8 December 2026 at 10:00.\n", '2026-12-08', '10:00'),
    ("Praxis Dr. Muster\nHauptstr. 1\n12345 Rheinstadt\nFrau Lena Winter\nWeg 2\n12345 Rheinstadt\n23. November 2026\nSehr geehrte Frau Winter,\nIhr Termin am 4. Dezember 2026 wurde abgesagt, Ihr neuer Termin ist am 8. Dezember 2026 um 10:00 Uhr.\n", '2026-12-08', '10:00'),
    ("Praxis Dr. Muster\nHauptstr. 1\n12345 Rheinstadt\nFrau Lena Winter\nWeg 2\n12345 Rheinstadt\n23. November 2026\nSehr geehrte Frau Winter,\nIhr Termin am 10. Dezember 2026 um 14:45 Uhr ist nicht abgesagt. Wir freuen uns auf Sie.\n", '2026-12-10', '14:45'),
    ("Praxis Dr. Muster\nHauptstr. 1\n12345 Rheinstadt\nFrau Lena Winter\nWeg 2\n12345 Rheinstadt\n23. November 2026\nSehr geehrte Frau Winter,\nIhr Termin ist am 10. Dezember 2026 um 14:45 Uhr. Wird er nicht bis zum 8. Dezember 2026 abgesagt, berechnen wir 40 EUR.\n", '2026-12-10', '14:45'),
    ("Praxis Dr. Muster\nHauptstr. 1\n12345 Rheinstadt\nFrau Lena Winter\nWeg 2\n12345 Rheinstadt\n23. November 2026\nSehr geehrte Frau Winter,\nIhr Termin am 10. Dezember 2026 um 14:45 Uhr bleibt, die Besprechung danach f\u00e4llt aus.\n", '2026-12-10', '14:45'),
    ("Fernley Surgery\n1 High Street\nFernley FN1 2AB\nMs Lena Winter\n2 Lane\nFernley\n23 November 2026\nDear Ms Winter,\nYour appointment has been rescheduled from 8 December 2026 at 10:00 to 4 December 2026 at 9:00.\n", '2026-12-04', '09:00'),
    ("Fernley Surgery\n1 High Street\nFernley FN1 2AB\nMs Lena Winter\n2 Lane\nFernley\n23 November 2026\nDear Ms Winter,\nYour appointment has been moved to 8 December 2026 at 10:00 (previously 4 December 2026 at 9:00).\n", '2026-12-08', '10:00'),
    ("Praxis Dr. Muster\nHauptstr. 1\n12345 Rheinstadt\nFrau Lena Winter\nWeg 2\n12345 Rheinstadt\n23. November 2026\nSehr geehrte Frau Winter,\nIhr Termin wurde auf den 8. Dezember 2026 um 10:00 Uhr verlegt, statt 4. Dezember 2026 um 9:00 Uhr.\n", '2026-12-08', '10:00'),
]


@pytest.mark.parametrize("text, when, time", REVIEW)
def test_the_appointments_of_the_review_stay(text, when, time):
    assert [i for i in items(text) if i[1] == "appointment"] == [(when, "appointment", time)]
