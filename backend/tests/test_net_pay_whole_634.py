"""#634: the net pay of every payslip is read from the whole documents of the workspace, not only from the passages.

MSI 15 Dec 2026 (qwen3.8:27b), de/es/it/tr Q05 of the everyday kit: the passages of the answer held only one payslip's net
line, so NET PAY FACTS had no difference to give and the model said the net pay was not in the documents. The cases are
the net lines of the kit's two payslips and its bank statement in ten languages (non-Latin text in escapes, R2).
"""
import json
from datetime import date

import pytest

from app.services import net_pay, weekday_calendar
from app.services.locale_rules import normalize_digits

CASES = json.loads('{"en": {"q": "How much more net pay did I get in November than in October, and why?", "docs": {"02_payslip_2026-11.txt": "NORTHGATE LOGISTICS LTD - PAYSLIP\\nNET PAY                              \\u00a32,131.82", "14_payslip_2026-10_scan.txt": "N0RTHGATE L0GISTICS LTD - PAYSL1P\\nNET PAY                             \\u00a32,035.34", "03_bank_statement_2026-11.txt": "YORKSHIRE MERIDIAN BANK - CURRENT ACCOUNT STATEMENT"}, "diff": "96.48"}, "de": {"q": "Wie viel mehr netto habe ich im November bekommen als im Oktober, und warum?", "docs": {"02_payslip_2026-11.txt": "RHEINFELD LOGISTIK GMBH - ABRECHNUNG DER BRUTTO/NETTO-BEZ\\u00dcGE\\nNETTOVERDIENST / AUSZAHLUNGSBETRAG        2.471,05 EUR", "14_payslip_2026-10_scan.txt": "RHEINFELD L0GISTIK GMBH - ABRECHNUNG DER BRUTT0/NETT0-BEZ\\u00dcGE\\nNETT0VERDIENST / AUSZAHLUNGSBETRAG        2.364,62 EUR", "03_bank_statement_2026-11.txt": "RHEINISCHE B\\u00dcRGERBANK eG - KONTOAUSZUG"}, "diff": "106,43"}, "fr": {"q": "Combien ai-je touch\\u00e9 de plus en net en novembre qu\'en octobre, et pourquoi ?", "docs": {"02_payslip_2026-11.txt": "RH\\u00d4NE LOGISTIQUE SAS \\u2013 BULLETIN DE PAIE\\nNET \\u00c0 PAYER AVANT IMP\\u00d4T SUR LE REVENU                                 2 226,90\\nNET PAY\\u00c9 EN EUROS                                                     2 148,63", "14_payslip_2026-10_scan.txt": "RH0NE L0GISTIQUE SAS - BULLETlN DE PAlE\\nNET A PAYER AVANT lMP0T SUR LE REVENU                               2 106,11\\nNET PAYE EN EUR0S                                                   2 027,52", "03_bank_statement_2026-11.txt": "CR\\u00c9DIT RHODANIEN \\u2013 RELEV\\u00c9 DE COMPTE COURANT"}, "diff": "121,11"}, "es": {"q": "\\u00bfCu\\u00e1nto m\\u00e1s cobr\\u00e9 neto en noviembre que en octubre, y por qu\\u00e9?", "docs": {"02_payslip_2026-11.txt": "RECIBO INDIVIDUAL JUSTIFICATIVO DEL PAGO DE SALARIOS (N\\u00d3MINA)\\nL\\u00cdQUIDO TOTAL A PERCIBIR (A - B)                     2.093,04", "14_payslip_2026-10_scan.txt": "REClB0 lNDlVlDUAL JUSTlFlCATlV0 DEL PAG0 DE SALARl0S (N0MlNA)\\nLlQUlD0 T0TAL A PERClBlR (A - B)                     1.997,00", "03_bank_statement_2026-11.txt": "CAJA RURAL ALBUFERA - EXTRACTO DE CUENTA CORRIENTE"}, "diff": "96,04"}, "it": {"q": "Quanto ho preso di netto in pi\\u00f9 a novembre rispetto a ottobre, e perch\\u00e9?", "docs": {"02_payslip_2026-11.txt": "LOGISTICA PADANA S.R.L. - CEDOLINO PAGA (BUSTA PAGA)\\nNETTO IN BUSTA                                         1.669,31", "14_payslip_2026-10_scan.txt": "L0GISTICA PADANA S.R.L. - CED0LIN0 PAGA\\nNETT0 IN BUSTA                                        1.588,90", "03_bank_statement_2026-11.txt": "BANCA EMILIANA DI CREDITO S.p.A. - ESTRATTO CONTO CORRENTE"}, "diff": "80,41"}, "tr": {"q": "Kas\\u0131m ay\\u0131nda ekime g\\u00f6re ne kadar fazla net maa\\u015f ald\\u0131m ve neden?", "docs": {"02_payslip_2026-11.txt": "K\\u00d6RFEZ LOJ\\u0130ST\\u0130K A.\\u015e. - \\u00dcCRET BORDROSU\\nNET \\u00d6DENEN                                 36.942,28 TL", "14_payslip_2026-10_scan.txt": "K0RFEZ L0J\\u0130ST\\u0130K A.\\u015e. - \\u00dcCRET B0RDR0SU\\nNET \\u00d6DENEN                               35.297,71 TL", "03_bank_statement_2026-11.txt": "EGE YILDIZ BANKASI A.\\u015e. - VADES\\u0130Z TL HESAP EKSTRES\\u0130"}, "diff": "1.644,57"}, "ar": {"q": "\\u0628\\u0643\\u0645 \\u0632\\u0627\\u062f \\u0635\\u0627\\u0641\\u064a \\u0645\\u0631\\u062a\\u0628\\u064a \\u0641\\u064a \\u0646\\u0648\\u0641\\u0645\\u0628\\u0631 \\u0639\\u0646 \\u0623\\u0643\\u062a\\u0648\\u0628\\u0631\\u060c \\u0648\\u0644\\u0645\\u0627\\u0630\\u0627\\u061f", "docs": {"02_payslip_2026-11.txt": "\\u0634\\u0631\\u0643\\u0629 \\u0627\\u0644\\u0623\\u0641\\u0642 \\u0644\\u0644\\u062e\\u062f\\u0645\\u0627\\u062a \\u0627\\u0644\\u0644\\u0648\\u062c\\u0633\\u062a\\u064a\\u0629 \\u0634.\\u0645.\\u0645 - \\u0645\\u0641\\u0631\\u062f\\u0627\\u062a \\u0627\\u0644\\u0645\\u0631\\u062a\\u0628 (\\u0642\\u0633\\u064a\\u0645\\u0629 \\u0627\\u0644\\u0631\\u0627\\u062a\\u0628)\\n\\u0635\\u0627\\u0641\\u064a \\u0627\\u0644\\u0645\\u0631\\u062a\\u0628                                 15,098.14 \\u062c.\\u0645", "14_payslip_2026-10_scan.txt": "\\u0634\\u0631\\u0643\\u0647 \\u0627\\u0644\\u0627\\u0641\\u0642 \\u0644\\u0644\\u062e\\u062f \\u0645\\u0627\\u062a \\u0627\\u0644\\u0644\\u0648\\u062c\\u0633\\u062a\\u064a\\u0647 \\u0634.\\u0645.\\u0645 - \\u0645\\u0641\\u0631\\u062f \\u0627\\u062a \\u0627\\u0644\\u0645\\u0631\\u062a\\u0628\\n\\u0635\\u0627\\u0641\\u0649 \\u0627\\u0644\\u0645\\u0631\\u062a\\u0628                               14,522.50 \\u062c.\\u0645", "03_bank_statement_2026-11.txt": "\\u0645\\u0635\\u0631\\u0641 \\u0627\\u0644\\u0648\\u0627\\u062d\\u0629 \\u0627\\u0644\\u062a\\u062c\\u0627\\u0631\\u064a - \\u0643\\u0634\\u0641 \\u062d\\u0633\\u0627\\u0628 \\u062c\\u0627\\u0631\\u064a"}, "diff": "575.64"}, "fa": {"q": "\\u062e\\u0627\\u0644\\u0635 \\u062d\\u0642\\u0648\\u0642\\u0645 \\u062f\\u0631 \\u0622\\u0628\\u0627\\u0646 \\u0686\\u0642\\u062f\\u0631 \\u0628\\u06cc\\u0634\\u062a\\u0631 \\u0627\\u0632 \\u0645\\u0647\\u0631 \\u0628\\u0648\\u062f \\u0648 \\u0686\\u0631\\u0627\\u061f", "docs": {"02_payslip_2026-11.txt": "\\u0634\\u0631\\u06a9\\u062a \\u0644\\u062c\\u0633\\u062a\\u06cc\\u06a9 \\u0622\\u0631\\u0627\\u062f \\u062a\\u0631\\u0627\\u0628\\u0631 - \\u0641\\u06cc\\u0634 \\u062d\\u0642\\u0648\\u0642\\u06cc\\n\\u062e\\u0627\\u0644\\u0635 \\u067e\\u0631\\u062f\\u0627\\u062e\\u062a\\u06cc                              \\u06f4\\u06f4\\u06f8\\u066c\\u06f7\\u06f5\\u06f4\\u066c\\u06f4\\u06f0\\u06f0", "14_payslip_2026-10_scan.txt": "\\u0634\\u0631\\u06a9\\u062a \\u0644\\u062c\\u0633\\u062a\\u06cc\\u06a9 \\u0622\\u0631\\u0627\\u062f \\u062a\\u0631\\u0627\\u0628\\u0631 - \\u0641\\u06cc\\u0634 \\u062d\\u0642\\u0648 \\u0642\\u06cc\\n\\u062e\\u0627\\u0644\\u0635 \\u067e\\u0631\\u062f\\u0627\\u062e\\u0646\\u06cc                            \\u06f4\\u06f2\\u06f3\\u066c\\u06f0\\u06f0\\u06f0\\u066c\\u06f0\\u06f0\\u06f0", "03_bank_statement_2026-11.txt": "\\u0628\\u0627\\u0646\\u06a9 \\u0646\\u06cc\\u06a9\\u0627\\u0646 - \\u0635\\u0648\\u0631\\u062a\\u200c\\u062d\\u0633\\u0627\\u0628 \\u06af\\u0631\\u062f\\u0634 \\u062d\\u0633\\u0627\\u0628 \\u0642\\u0631\\u0636\\u200c\\u0627\\u0644\\u062d\\u0633\\u0646\\u0647 \\u062c\\u0627\\u0631\\u06cc"}, "diff": "25,754,400"}, "zh": {"q": "\\u621111\\u6708\\u7684\\u5b9e\\u53d1\\u5de5\\u8d44\\u6bd410\\u6708\\u591a\\u4e86\\u591a\\u5c11\\uff1f\\u4e3a\\u4ec0\\u4e48\\uff1f", "docs": {"02_payslip_2026-11.txt": "\\u676d\\u5dde\\u5317\\u5cb8\\u542f\\u7a0b\\u7269\\u6d41\\u6709\\u9650\\u516c\\u53f8 \\u5de5\\u8d44\\u6761\\n\\u5b9e\\u53d1\\u5de5\\u8d44                                10,301.88", "14_payslip_2026-10_scan.txt": "\\u676d\\u5dde\\u5317\\u5cb8\\u542f\\u7a0b\\u7269\\u6d41\\u6709\\u9650\\u516c \\u53f8   \\u5de5 \\u8d44 \\u6742\\n\\u5b9e\\u53d1\\u5de5\\u8d44                               9,231.00", "03_bank_statement_2026-11.txt": "\\u94b1\\u5858\\u6c47\\u901a\\u94f6\\u884c \\u4e2a\\u4eba\\u8d26\\u6237\\u4ea4\\u6613\\u660e\\u7ec6"}, "diff": "1,070.88"}, "ja": {"q": "11\\u6708\\u306e\\u624b\\u53d6\\u308a\\u306f10\\u6708\\u3088\\u308a\\u3044\\u304f\\u3089\\u591a\\u304b\\u3063\\u305f\\u3067\\u3059\\u304b\\uff1f\\u305d\\u306e\\u7406\\u7531\\u3082\\u6559\\u3048\\u3066\\u304f\\u3060\\u3055\\u3044\\u3002", "docs": {"02_payslip_2026-11.txt": "\\u682a\\u5f0f\\u4f1a\\u793e\\u30cf\\u30fc\\u30d0\\u30fc\\u30e9\\u30a4\\u30f3\\u7269\\u6d41\\u3000\\u7d66\\u4e0e\\u660e\\u7d30\\u66f8\\n\\u5dee\\u5f15\\u652f\\u7d66\\u984d\\uff08\\u624b\\u53d6\\u308a\\uff09       244,768\\u5186", "14_payslip_2026-10_scan.txt": "\\u682a\\u5f0f\\u4f1a\\u793e\\u30cf\\u4e00\\u30d0\\u30fc\\u30e9\\u30a4\\u30f3\\u7269\\u6d41\\u3000\\u7d66\\u4e0e\\u660e\\u7d30\\u66f8\\n\\u5dee\\u5f15\\u652f\\u7d66\\u984d(\\u624b\\u53d6\\u308a)\\u3000\\u3000\\u3000 227,954\\u5186", "03_bank_statement_2026-11.txt": "\\u306f\\u307e\\u304b\\u305c\\u9280\\u884c\\u3000\\u666e\\u901a\\u9810\\u91d1 \\u5165\\u51fa\\u91d1\\u660e\\u7d30"}, "diff": "16,814"}}')
LANGS = list(CASES)
TODAY = date(2026, 12, 15)


class Collection:
    def __init__(self, docs, fail=False):
        self.docs, self.fail, self.got = docs, fail, 0

    def count(self):
        if self.fail:
            raise RuntimeError("store not ready")
        return len(self.docs)

    def get(self, include=None):
        self.got += 1
        names = list(self.docs)
        return {"ids": [f"id{i}_c0" for i in range(len(names))], "documents": [self.docs[n] for n in names],
                "metadatas": [{"source": f"/data/ws/1a2b3c4d_{n}", "file_name": n, "chunk": 0} for n in names]}


class Rag:
    def __init__(self, collection):
        self.collection = collection

    def get_or_create_collection(self, workspace_id, user_id):
        return self.collection


def passage(name, text):
    return f"[Document: {name} (Chunk 1)]\n{text}"


@pytest.mark.parametrize("lang", LANGS)
def test_the_difference_comes_from_the_whole_documents(lang):
    case = CASES[lang]
    november = "02_payslip_2026-11.txt"
    # the passages of the answer: only November's payslip (the October scan was not retrieved)
    only = passage(november, case["docs"][november])
    assert "difference:" not in net_pay.section(case["q"], only)
    rag = Rag(Collection(case["docs"]))
    part = weekday_calendar.prompt_part(TODAY, case["q"], only, "", workspace=(rag, 7, 1))
    block = part[part.index("NET PAY FACTS ("):]
    assert "[14_payslip_2026-10_scan.txt]" in block and f"[{november}]" in block
    diff = block.split("difference:", 1)[1].splitlines()[0]
    assert normalize_digits(case["diff"]).replace(",", "").replace(".", "") in normalize_digits(diff).replace(",", "").replace(".", "").replace("\u066c", "").replace("\u066b", "")
    assert "03_bank_statement" not in block


@pytest.mark.parametrize("lang", LANGS)
def test_other_questions_do_not_read_the_documents(lang):
    collection = Collection(CASES[lang]["docs"])
    assert net_pay.whole_documents("When is my dentist appointment?", (Rag(collection), 7, 1)) == ""
    assert collection.got == 0


def test_no_workspace_or_a_store_error_leaves_the_passages_only():
    q = CASES["de"]["q"]
    assert net_pay.whole_documents(q, None) == ""
    assert net_pay.whole_documents(q, (Rag(Collection({})), None, 1)) == ""
    assert net_pay.whole_documents(q, (Rag(Collection(CASES["de"]["docs"], fail=True)), 7, 1)) == ""
    text = net_pay.whole_documents(q, (Rag(Collection(CASES["de"]["docs"])), 7, 1))
    assert text.startswith("[Document: 02_payslip_2026-11.txt]") and "[Document: 14_payslip_2026-10_scan.txt]" in text
