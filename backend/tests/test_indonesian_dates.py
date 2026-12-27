"""Indonesian (id, the 14th language of the app) in the date checks of answers: the corrections after an Indonesian answer
are Indonesian, and Indonesian dates ("14 Desember 2026", "tgl 14/12/2026"), months, weekdays and periods are read like
those of the other languages. Indonesian is written in Latin letters, so its words are bound to their own context where
the same letters mean something else: "senin" is Turkish for "your", "minggu" is "week" as well as Sunday, "Lima" a city
and "Mei" a name."""
from datetime import date

from app.services import (date_check, date_facts, date_roles, month_covered, notice_end, relative_weekday,
                          source_weekdays, user_dates, weekday_calendar)
from app.services.deadlines_service import LABELS

TODAY = date(2026, 12, 21)  # a Monday


def _doc(text, name="gym.txt"):
    return f"[Document: {name} (Page 1)]\n{text}\n\n"


# ---- dates and periods ---------------------------------------------------------------------------------------------

def test_indonesian_dates_are_read_day_first():
    assert date_facts.dates_in("Hari ini 15 Desember 2026; tenggatnya tgl 1 Maret 2027.") == [date(2026, 12, 15), date(2027, 3, 1)]
    assert date_facts.dates_in("Senin, 14 Desember 2026") == date_facts.dates_in("tgl 14/12/2026") == [date(2026, 12, 14)]
    assert date_facts.dates_in("tanggal 3 Agustus 2027, 1 Pebruari 2027 dan 5 Nopember 2027") == [
        date(2027, 8, 3), date(2027, 2, 1), date(2027, 11, 5)]
    assert date_facts.stated_today("Hari ini Selasa, 15 Desember 2026. Kapan masa itu berakhir?") == date(2026, 12, 15)


def test_indonesian_periods_are_read():
    assert date_facts.periods("masa pemberitahuan dua bulan, atau satu bulan, 30 (tiga puluh) hari, 3 minggu; dalam "
                              "empat belas hari; 2 pekan") == [
        (2, "months"), (1, "months"), (30, "days"), (3, "weeks"), (14, "days"), (2, "weeks")]
    assert date_facts.periods("paling lambat sebulan sebelum berakhirnya kontrak") == [(1, "months")]
    assert date_facts.periods("diminum tiga kali sehari; sebulan sekali") == []   # a day, once a month: no period
    assert date_facts.periods("dalam 14 hari kerja") == []                         # working days: left to the letter


def test_indonesian_number_words_count_only_before_indonesian_units():
    assert date_facts.periods("We arrived in Lima days ago.") == []   # "lima" is five, and a city
    assert date_facts.periods("dua days, tiga weeks") == []
    assert date_facts.periods("thirty days, zwei Wochen, 3 meses") == [(30, "days"), (2, "weeks"), (3, "months")]


# ---- the corrections after an answer ----------------------------------------------------------------------------------

def test_the_corrections_after_an_indonesian_answer_are_indonesian():
    assert date_check.line("id", date(2027, 2, 13)) == (
        "\n\n**Koreksi:** menurut tanggal dalam dokumen Anda, hari terakhir masa pemberitahuan pengakhiran adalah "
        "Sabtu, 13 Februari 2027.")
    assert date_check.line("id-ID", date(2027, 2, 13), "period") == (
        "\n\n**Koreksi:** dihitung menurut kalender, hari terakhir jangka waktu ini adalah Sabtu, 13 Februari 2027.")
    assert date_check.LETTER_TEXTS["id"].startswith("**Catatan:** ") and "{date}" in date_check.LETTER_TEXTS["id"]
    assert date_check.missing_line("Bayar paling lambat 31 Juni 2027.", TODAY, "id") == (
        "\n\n**Koreksi:** tanggal 31 Juni 2027 tidak ada; bulan Juni hanya 30 hari.")
    assert date_check.missing_line("Bayar paling lambat 31 Desember 2027.", TODAY, "id") == ""
    assert date_check.local_notes("15 Bahman 1405 (= Sunday, 31 January 2027)", "Indonesian") == (
        "15 Bahman 1405 (= Minggu, 31 Januari 2027)")
    assert date_check.strip("Teks.\n\n**Koreksi:** 12 Januari 2027 adalah hari Selasa.") == "Teks."
    assert date_check.weekday_name(2, "id") == "Rabu" and date_check.say(date(2026, 12, 14), "id") == "Senin, 14 Desember 2026"
    assert set(date_check.TEXTS) == set(date_check.WEEKDAY_TEXTS) == set(date_check.MISSING_TEXTS) == set(date_check.LETTER_TEXTS)


def test_a_wrong_weekday_beside_an_indonesian_date():
    wrong = "\n\n**Koreksi:** 12 Januari 2027 adalah hari Selasa."
    assert date_check.weekday_line("Janji temu pada hari Senin, 12 Januari 2027.", TODAY, "id") == wrong
    assert date_check.weekday_line("Janji temu Senin, 12 Januari 2027.", TODAY, "id") == wrong
    assert date_check.weekday_line("Janji temu Rabu, tanggal 12 Januari 2027.", TODAY, "id") == wrong
    friday = "\n\n**Koreksi:** 15 Januari 2027 adalah hari Jumat."
    assert date_check.weekday_line("15 Januari 2027 jatuh pada hari Rabu.", TODAY, "id") == friday
    assert date_check.weekday_line("Tanggal 15 Januari 2027 adalah hari Minggu.", TODAY, "id") == friday
    assert date_check.weekday_line("Tenggatnya 15 Januari 2027 (Minggu).", TODAY, "id") == friday
    assert date_check.weekday_line("Bayar paling lambat 15 Januari 2027. Tanggal itu jatuh pada hari Kamis.", TODAY, "id") == friday
    assert date_check.weekday_line("Jum'at, 14 Januari 2027", TODAY, "id") == "\n\n**Koreksi:** 14 Januari 2027 adalah hari Kamis."
    for right in ("Tenggatnya Jumat, 15 Januari 2027.", "Tenggatnya hari Jum'at, 15 Januari 2027.", "15 Januari 2027 adalah hari Jumat.",
                  "Minggu, 17 Januari 2027", "Ahad, 17 Januari 2027", "tgl 17/01/2027 (hari Minggu)"):
        assert date_check.weekday_line(right, TODAY, "id") == "", right


def test_minggu_as_week_is_no_sunday():
    for text in ("Dalam 2 minggu, 15 Januari 2027, Anda harus membayar.", "Minggu depan, 15 Januari 2027, tagihan jatuh tempo.",
                 "Bayar dalam 2 Minggu 15 Januari 2027.", "Minggu ini, 15 Januari 2027, toko tutup.",
                 "Tenggatnya dua minggu lagi: 15 Januari 2027."):
        assert date_check.weekday_line(text, TODAY, "id") == "", text
        assert not [m.group(0) for m in date_check._WEEKDAY.finditer(text)], text
    # a question for the weekday: "minggu" (week) beside the one weekday of the answer does not make two
    assert date_check.weekday_line("Tanggal 15 Januari 2027 jatuh dua minggu lagi, pada hari Kamis.", TODAY, "id",
                                   "15 Januari 2027 itu hari apa?") == "\n\n**Koreksi:** 15 Januari 2027 adalah hari Jumat."
    assert date_check.WEEKDAY_ASKED.search("Tanggal 15 Januari 2027 jatuh pada hari apa?")


def test_the_indonesian_weekdays_change_no_other_language():
    # "senin" is "your" in Turkish: 15 December 2026 is a Tuesday, and nobody said Monday
    for text in ("Senin 15 Aralık 2026 tarihli randevun var.", "senin 15.12.2026 tarihli mektubun geldi.",
                 "Bu kitap senin, 15 Aralık 2026 tarihinde aldın."):
        assert date_check.weekday_line(text, TODAY, "tr") == "", text
    assert date_check.weekday_line("15 Aralık 2026 Pazartesi", TODAY, "tr") == "\n\n**Düzeltme:** 15 Aralık 2026 bir Salı günüdür."
    assert date_check.weekday_line("Ahad Karimi, 15 December 2026", TODAY, "en") == ""  # a name
    assert date_check.weekday_line("Monday, 15 December 2026", TODAY, "en") == "\n\n**Correction:** 15 December 2026 is a Tuesday."
    # the names stay out of the list every reader of weekday names uses as plain words
    assert "Indonesian" not in weekday_calendar.LOCAL_WEEKDAYS
    assert weekday_calendar.local_names("Indonesian") == "Senin Selasa Rabu Kamis Jumat Sabtu Minggu".split()
    assert weekday_calendar.local_names("German")[0] == "Montag" and weekday_calendar.local_names(None) == []


def test_a_wrong_result_date_of_an_indonesian_answer_is_found():
    assert date_check.wrong_date("Masa pemberitahuan berakhir pada 20 Februari 2027.", date(2027, 2, 13), "", TODAY,
                                 "Jika saya mengakhiri kontrak hari ini, kapan masa pemberitahuan berakhir?") == date(2027, 2, 20)


def test_a_wrong_weekday_beside_today_in_indonesian():
    text = "Hari ini hari Sabtu, toko buka pukul 9.00."
    (right, start, end), = relative_weekday.wrong(text, TODAY, "id")
    assert right == 0 and text[start:end] == "Sabtu"
    (right, start, end), = relative_weekday.wrong("Besok Sabtu, toko tutup.", TODAY, "id")
    assert right == 1
    (right, start, end), = relative_weekday.wrong("Hari ini Minggu, toko tutup.", TODAY, "id")
    assert right == 0
    for fine in ("Hari ini adalah hari Senin.", "Hari ini Senin, toko buka.", "Lusa, Rabu, kami datang.", "Kemarin (Minggu) saya datang.",
                 "Kalau hari ini hari Sabtu, toko tutup.", "Jika besok Sabtu, toko tutup.", "Minggu depan toko tutup hari ini."):
        assert relative_weekday.wrong(fine, TODAY, "id") == [], fine


def test_indonesian_weekdays_of_web_pages():
    text = "Senin - Jumat 09.00-17.00, Sabtu 09.00-12.00, hari Minggu tutup."
    places = source_weekdays._places(text)
    assert sorted(places.values()) == [0, 4, 5, 6] and {text[a:b] for a, b in places} == {"Senin", "Jumat", "Sabtu", "hari Minggu"}
    assert sorted(source_weekdays._places("Senin tutup. Selasa\u2013Minggu buka.").values()) == [0, 1, 6]
    # "your" in Turkish, and "week"
    assert source_weekdays._places("Bu kitap senin. Senin kitabın burada. Buka minggu depan, 2 Minggu lagi.") == {}


def test_a_question_about_an_indonesian_month():
    assert month_covered.asked_month("Berapa sewa yang saya bayar pada bulan Oktober?") == (10, None, "gregorian")
    assert month_covered.asked_month("Berapa yang saya bayar di Maret 2026?") == (3, 2026, "gregorian")
    assert month_covered.asked_month("Berapa pengeluaran saya bulan Mei?") == (5, None, "gregorian")
    assert month_covered.asked_month("Berapa yang saya bayar pada 3 Mei 2026?") is None  # a day, not a month
    assert month_covered.asked_month("How much did Mei pay?") is None                    # a name
    for question in ("Berapa yang saya bayar?", "Berapa pengeluaran saya?", "Berapa gaji yang saya terima? Sudah diterima?"):
        assert month_covered._MONEY.search(question), question
    assert not month_covered._MONEY.search("Terima kasih, sampai jumpa bulan Agustus.")


def test_an_indonesian_date_of_the_user_comes_back_with_its_month():
    said = ["Janji temu dokter gigi saya tanggal 3 April 2027. Apa yang harus saya bawa?"]
    assert user_dates.UserDates(said, [], "id").fix("Janji temu dokter gigi Anda tanggal 3 Mei 2027. Bawa kartu Anda.") == (
        "Janji temu dokter gigi Anda tanggal 3 April 2027. Bawa kartu Anda.")
    other = "Pada 3 Mei 2027 bank tutup."  # another matter: the date stays
    assert user_dates.UserDates(said, [], "id").fix(other) == other
    later = "Janji temu berikutnya setelah itu tanggal 3 Mei 2027."  # the next one: another date
    assert user_dates.UserDates(said, [], "id").fix(later) == later
    tables = (user_dates._OTHER, user_dates._END, user_dates._OWN, user_dates._AND, user_dates._PLAIN, user_dates._NAMES, user_dates._MAY)
    assert all("id" in table for table in tables)


# ---- the roles of the dates of a letter, the calendar, the last day to cancel -------------------------------------

def test_the_indonesian_words_of_the_date_roles():
    for rule, text in ((date_roles.SIGNED, "kontrak ditandatangani pada"), (date_roles.TERM, "masa kontrak 12 bulan"),
                       (date_roles.RENEWAL, "kontrak diperpanjang otomatis"), (date_roles.RECURRING, "setiap tahun"),
                       (date_roles.ACT, "mengajukan keberatan"), (date_roles.REFUSE, "jika Anda tidak ingin memperpanjang"),
                       (date_roles._PRICE, "seharga Rp 150.000"), (date_roles._PRICE, "150.000 rupiah"), (date_roles._PRICE, "IDR 150.000"),
                       (date_roles.HEADER_LINE, "Tanggal: 14 Desember 2026"), (date_roles.HEADER_LINE, "Perihal: Tagihan"),
                       (date_roles._SENDER_LINE, "Dari: PLN"), (date_roles.BOOKING_LABEL, "Tanggal transaksi: ")):
        assert rule.search(text), text
    assert not date_roles.HEADER_LINE.search("Tanggal jatuh tempo: 14 Desember 2026")  # a due date is no head of a letter
    assert not date_roles._PRICE.search("RT 05 RW 02, Rp")


def test_the_calendar_words_in_indonesian():
    assert set(LABELS["id"]) == set(LABELS["en"]) and LABELS["id"]["deadline"] == "Tenggat"
    assert LABELS["id"]["source"].format(file="a.pdf", page=2) == "Sumber: a.pdf, halaman 2"
    assert LABELS["id"]["line"].format(line=7) == ", baris 7"


def test_an_indonesian_contract_gives_its_last_day_to_cancel():
    # the question in English: the rules of the question (notice_question) are not part of this test
    head = "Kontrak keanggotaan pusat kebugaran.\n"
    end = "Kontrak ini berakhir pada tanggal 31 Maret 2027.\n"
    clause = "Kontrak dapat diakhiri dengan pemberitahuan tertulis paling lambat 1 bulan sebelum berakhirnya kontrak."
    for e in (end, "Masa kontrak: 1 April 2026 sampai dengan 31 Maret 2027.\n", "Kontrak berlaku sampai dengan 31 Maret 2027.\n",
              "Tanggal berakhirnya kontrak: 31 Maret 2027.\n"):
        for c in (clause, "Anda dapat mengakhiri kontrak selambat-lambatnya 1 (satu) bulan sebelum masa kontrak berakhir.",
                  "Pengakhiran kontrak harus disampaikan sebulan sebelum berakhirnya kontrak."):
            p = notice_end.last_day("What is the last day to cancel?", _doc(head + e + c), TODAY)
            assert p and (p.n, p.unit, p.end, p.last) == (1, "months", date(2027, 3, 31), date(2027, 2, 28)), e + c
    p = notice_end.last_day("What is the last day to cancel?", _doc(head + end + "Anda dapat mengakhiri kontrak 30 hari sebelum akhir masa kontrak."), TODAY)
    assert p and (p.n, p.unit, p.last) == (30, "days", date(2027, 3, 1))


def test_a_doubt_in_an_indonesian_contract_gives_no_day():
    text = ("Kontrak keanggotaan pusat kebugaran.\nKontrak ini berakhir pada tanggal 31 Maret 2027.\n"
            "Kontrak dapat diakhiri dengan pemberitahuan tertulis paling lambat 1 bulan sebelum berakhirnya kontrak.")
    assert notice_end.last_day("What is the last day to cancel?", _doc(text), TODAY)
    for doubt in ("Kami mengonfirmasi pengakhiran kontrak Anda.", "Kontrak dapat diakhiri kapan saja.",
                  "Perusahaan dapat mengakhiri kontrak 2 bulan sebelum berakhirnya kontrak.", "Adendum kontrak tanggal 1 Mei 2026.",
                  "Diskon berakhir pada 31 Januari 2027.", "Pemberitahuan disampaikan paling lambat 10 hari kerja sebelumnya."):
        assert notice_end.last_day("What is the last day to cancel?", _doc(text + "\n" + doubt), TODAY) is None, doubt
    # one to two months, or to the end of a quarter: no single day
    for clause in ("Kontrak dapat diakhiri satu sampai 2 bulan sebelum berakhirnya kontrak.",
                   "Kontrak dapat diakhiri 1 bulan sebelum akhir kuartal."):
        assert notice_end.last_day("What is the last day to cancel?", _doc(text.rsplit("\n", 1)[0] + "\n" + clause), TODAY) is None, clause
