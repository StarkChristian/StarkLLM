"""Portuguese (pt, the 11th language of the app) in the date checks of answers, the reply letters and the package for the
tax advisor: a Portuguese answer, letter or package is written in Portuguese, not English, and Portuguese dates,
months, weekdays and periods are read like those of the other languages."""
import re
from datetime import date

from app.services import (date_check, date_facts, letter_periods, locale_rules, month_covered, relative_weekday,
                          reply_letters as rl, source_weekdays, tax_pack, user_dates)

FACTS = {"type": {"value": "invoice"}, "date": {"value": "2026-12-01"}, "amounts": [{"value": "96,00 EUR"}],
         "references": [{"kind": "invoice_number", "value": "2026-118", "page": 1, "text": "Fatura n.º 2026-118"}],
         "sender": None, "dates": []}
TODAY = date(2026, 12, 21)  # a Monday


# ---- reply letters -----------------------------------------------------------------------------------------------

def test_a_reply_letter_in_portuguese_is_a_formal_brazilian_letter():
    d = rl.draft("objection", FACTS, {1: ""}, {}, "2026-12-15", language="pt")
    text = d["text"]
    assert d["language"] == "pt" and d["language_from"] == "choice"
    assert "Prezados Senhores," in text and "Atenciosamente," in text
    assert "Assunto: Contestação – sua carta de 1º de dezembro de 2026" in text
    assert "Venho, por meio desta, contestar a sua fatura datada de 1º de dezembro de 2026 no valor de 96,00 EUR." in text
    assert "Número da fatura: 2026-118" in text and "15 de dezembro de 2026" in text
    assert "[Seu nome]" in text and "Dear Sir" not in text and not re.search(r"[{}]", text)
    assert d["ai_note"] == "Criado com a ajuda de IA (StarkLLM)"


def test_the_portuguese_body_of_the_model_keeps_no_invented_date_or_time_limit():
    checked = rl.check_body("Solicito o pagamento em 30 dias. Pagarei até 15 de janeiro de 2027. "
                            "Agradeço a atenção.", "pt", "", [], ["2026-12-01"])
    assert checked == {"text": "Agradeço a atenção.", "removed": 2}
    assert rl.check_body("Refiro-me à sua carta de 1º de dezembro de 2026.", "pt", "", [], ["2026-12-01"])["removed"] == 0
    assert rl.month_number("Março") == rl.month_number("marco") == 3


# ---- the dates of an answer --------------------------------------------------------------------------------------

def test_portuguese_dates_and_periods_are_read():
    assert date_facts.dates_in("Hoje é 15 de dezembro de 2026; o prazo vai até 1º de março de 2027.") == [
        date(2026, 12, 15), date(2027, 3, 1)]
    assert date_facts.stated_today("Hoje é terça-feira, 15 de dezembro de 2026. Quando termina?") == date(2026, 12, 15)
    assert date_facts.periods("aviso prévio de dois meses, ou um mês, 30 dias, 3 semanas; 10 dias úteis") == [
        (2, "months"), (1, "months"), (30, "days"), (3, "weeks")]


def test_the_corrections_after_a_portuguese_answer_are_portuguese():
    assert date_check.line("pt", date(2027, 2, 13)) == ("\n\n**Correção:** de acordo com as datas dos seus documentos, o "
                                                       "último dia do prazo de aviso prévio é sábado, 13 de fevereiro de 2027.")
    assert date_check.weekday_line("A consulta é na segunda-feira, 12 de janeiro de 2027.", TODAY, "pt") == (
        "\n\n**Correção:** 12 de janeiro de 2027 é terça-feira.")
    assert date_check.weekday_line("O prazo termina em 15 de janeiro de 2027, que é uma quarta-feira.", TODAY, "pt") == (
        "\n\n**Correção:** 15 de janeiro de 2027 é sexta-feira.")
    assert date_check.weekday_line("O prazo termina em 15 de janeiro de 2027, uma sexta-feira.", TODAY, "pt") == ""
    assert date_check.missing_line("Pague até 31 de junho de 2027.", TODAY, "pt") == (
        "\n\n**Correção:** 31 de junho de 2027 não existe; junho tem 30 dias.")
    assert date_check.local_notes("15 Bahman 1405 (= Sunday, 31 January 2027)", "Portuguese") == (
        "15 Bahman 1405 (= domingo, 31 de janeiro de 2027)")
    assert date_check.strip("Texto.\n\n**Correção:** 12 de janeiro de 2027 é terça-feira.") == "Texto."


def test_a_wrong_result_date_of_a_portuguese_answer_is_found():
    assert date_check.wrong_date("O aviso prévio termina em 20 de fevereiro de 2027.", date(2027, 2, 13), "", TODAY,
                                 "Se eu cancelar hoje, quando termina o aviso prévio?") == date(2027, 2, 20)


def test_a_portuguese_date_of_the_user_comes_back_with_its_month():
    dates = user_dates.UserDates(["Minha consulta no dentista é no dia 3 de abril de 2027. O que devo levar?"], [], "pt")
    assert dates.fix("Sua consulta no dentista é no dia 3 de maio de 2027. Leve o cartão de saúde.") == (
        "Sua consulta no dentista é no dia 3 de abril de 2027. Leve o cartão de saúde.")


def test_a_wrong_weekday_beside_tomorrow_in_portuguese():
    text = "Amanhã, sábado, a loja abre às 9h."
    (right, start, end), = relative_weekday.wrong(text, TODAY, "pt")
    assert right == 1 and text[start:end] == "sábado"
    assert relative_weekday.wrong("Amanhã, terça-feira, a loja abre às 9h.", TODAY, "pt") == []


def test_portuguese_weekdays_of_web_pages():
    places = source_weekdays._places("Fechado às segundas-feiras. Aberto aos sábados.")
    assert sorted(places.values()) == [0, 5]
    assert source_weekdays._places("Peça a segunda via do boleto.") == {}


def test_a_question_about_a_portuguese_month():
    assert month_covered.asked_month("Quanto paguei de aluguel em outubro?") == (10, None, "gregorian")
    assert month_covered.asked_month("Quanto paguei em marco de 2026?") == (3, 2026, "gregorian")


# ---- periods of a letter and the roles of its dates ---------------------------------------------------------------

def test_a_period_counted_from_a_portuguese_letter():
    text = ("[Document: notificacao.txt]\nData: 20/11/2026\nA contestação pode ser apresentada no prazo de 60 dias a "
            "partir da data desta notificação. Se o último dia cair num sábado ou domingo, o prazo passa para o "
            "primeiro dia útil seguinte.")
    (period,) = letter_periods.found(text)
    assert (period.n, period.unit, period.end, period.letter_moves) == (60, "days", date(2027, 1, 19), True)
    assert letter_periods.counted_periods("Devoluções: aceitamos trocas em até 30 dias.") == {(30, "days")}


def test_the_portuguese_words_of_the_date_roles():
    from app.services import date_roles  # adds its rules to locale_rules.RULES
    assert "pt" in locale_rules.RULES["signed"] and date_roles.SIGNED
    for name, text in (("signed", "O contrato foi assinado em"), ("booking_date", "Data de lançamento"),
                       ("contract_term", "Prazo de fidelidade de 12 meses"), ("renewal", "renovação automática"),
                       ("recurring", "todos os anos"), ("act_window", "inscrições abertas")):
        assert re.search(locale_rules.rule(name, ["pt"]), text, re.IGNORECASE), name


# ---- the package for the tax advisor --------------------------------------------------------------------------------

def test_the_tax_package_in_portuguese():
    assert tax_pack.lang_code("pt-BR") == "pt"
    assert tax_pack.folder_name("health", "pt") == "Saude"
    assert tax_pack.counted("pt", "made", 1, date="x") == "Criado em x. 1 documento."
    assert tax_pack.counted("pt", "made", 2, date="x") == "Criado em x. 2 documentos."
    assert tax_pack._local_date("2026-03-05", "pt") == "05/03/2026" and tax_pack._local_number("12.50", "pt") == "12,50"
    assert tax_pack._RULE_RES["work"].search(tax_pack._fold("Holerite de novembro"))
    assert tax_pack.RECEIPT.search(tax_pack._fold("Comprovante de pagamento"))
