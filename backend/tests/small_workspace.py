"""A small workspace for the retrieval plan (services/retrieval_plan.py): four documents of 2.6k to 19k characters,
about 37k in all, in English and in Persian, like the MSI model comparison of 9 Dec 2026 (01-contract.md, ...). Every
question has the words of its answer ("needle"), which are in one place of one document; the documents share their
vocabulary (rent, month, payment, contract), so the search has to choose. The texts are invented.

embed(): the stand-in of tests/test_own_language_search.py (hashed pairs of characters), no network and no model."""
import math
import zlib

DIMENSIONS = 128


def embed(text):
    from app.services.rag_service import _fold
    vec = [0.0] * DIMENSIONS
    letters = "".join(c for c in _fold(text) if c.isalnum())
    for i in range(len(letters) - 1):
        vec[zlib.crc32(letters[i:i + 2].encode()) % DIMENSIONS] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _fill(templates, size, start, label):
    """Numbered clauses from the templates until the text has size characters."""
    out, n = [], start
    while sum(len(p) + 2 for p in out) < size:
        t = templates[(n - start) % len(templates)]
        out.append(f"{label} {n}. " + t.format(n=n, a=(n * 37) % 90 + 10, b=(n * 13) % 28 + 1))
        n += 1
    return out


def _doc(title, parts, size, templates, label):
    """title, then the real clauses spread between filler clauses, to about size characters."""
    real = sum(len(p) + 2 for p in parts) + len(title)
    filler = _fill(templates, max(0, size - real), 100, label)
    step = max(1, len(filler) // (len(parts) + 1))
    body = []
    for i, part in enumerate(parts):
        body += filler[i * step:(i + 1) * step] + [part]
    body += filler[len(parts) * step:]
    return title + "\n\n" + "\n\n".join(body) + "\n"


EN_CONTRACT_FILL = [
    "The tenant keeps the stairwell clean in the weeks given in the house plan and reports damage to the landlord "
    "without delay. The landlord answers within {b} days.",
    "Payments under this agreement are made by bank transfer. A payment counts as made on the day the amount reaches "
    "the landlord's account; costs of the transfer are borne by the payer.",
    "The tenant may hang pictures and shelves. Holes are filled when the tenant moves out; the walls are left in a "
    "neutral colour. Section {n} does not apply to the cellar.",
    "Keys: the tenant receives {b} keys. A lost key is reported at once; the landlord may change the lock at the "
    "tenant's cost if the house is no longer safe.",
    "Rubbish is separated into paper, glass, packaging and residual waste. Bulky waste is collected on request; the "
    "tenant arranges the appointment with the city.",
    "Visitors may stay for up to {a} nights a year without the landlord's consent. Longer stays count as subletting "
    "and need written consent.",
    "Bicycles are kept in the bicycle room, not in the stairwell. Prams may stand in the hall as long as the escape "
    "route stays free.",
    "Washing machines are connected by a specialist. The tenant is liable for water damage caused by a hose that was "
    "not fitted properly.",
]
EN_CONTRACT = [
    "Section 4. Rent. The monthly base rent is EUR 1,240, due in advance on the third working day of each month. "
    "In addition the tenant pays an advance on operating costs of EUR 210 per month.",
    "Section 5. Security deposit. The tenant pays a security deposit of EUR 3,720, which is three monthly base rents. "
    "It may be paid in three instalments.",
    "Section 11. Animals. Small animals in cages may be kept. Cats are allowed; dogs require written consent of the "
    "landlord, which may only be refused for good reason.",
    "Section 14. Termination. The tenant may end the tenancy with three months' notice, given in writing to the "
    "landlord by the third working day of a month.",
]
EN_INSURANCE_FILL = [
    "The policyholder reports every change of the vehicle's use within {b} days. A wrong statement may reduce the "
    "payment in case of a claim.",
    "Cover applies in Europe and in the countries of the green card. For trips of more than {a} days abroad the "
    "insurer must be told beforehand.",
    "The no-claims class is set every year on 1 January. A claim the policyholder pays back within six months does "
    "not change the class.",
    "Glass breakage is covered without a deductible when the windscreen is repaired instead of replaced.",
    "Payments of the insurer are made to the account given in the policy within {b} working days after the claim has "
    "been settled.",
    "Damage by animals of any kind is covered under partial cover, including bites of martens to cables and hoses.",
]
EN_INSURANCE = [
    "Premium. The annual premium for liability and comprehensive cover is EUR 684.20, payable on 1 January.",
    "Deductible. For comprehensive cover the policyholder bears a deductible of EUR 300 per claim; for partial cover "
    "EUR 150.",
    "Claims. Report an accident within one week. The claims hotline is 0800 555 0199, day and night.",
]
EN_LETTER_FILL = [
    "Your router stays the property of NetWave and is returned within {b} days after the end of the contract.",
    "You find all invoices in the customer portal. Paper invoices cost EUR 1.50 each.",
    "Our technicians can be reached Monday to Saturday from 8 to 20 o'clock under the number on your invoice.",
    "The bandwidth of your line depends on the distance to the distribution box; we guarantee {a} percent of it.",
]
EN_LETTER = [
    "Dear customer, because of higher network costs the monthly price of your tariff NetWave 250 rises to EUR 44.99 "
    "from 1 March 2027.",
    "You may cancel the contract because of this change until 15 February 2027, without costs.",
]
EN_PAYSLIP = (
    "Payslip November 2026\n\nEmployee: Jana Berger, personnel number 4471. Tax class III, church tax none.\n\n"
    "Gross pay EUR 4,350.00. Statutory deductions: income tax EUR 512.18, solidarity surcharge EUR 0.00, pension "
    "insurance EUR 404.55, unemployment insurance EUR 56.55, health insurance EUR 354.53, care insurance EUR 107.82.\n\n"
    "Net pay EUR 2,914.37, transferred to the account ending 0815 on 28 November 2026.\n\n"
    "Holiday entitlement: 30 days, taken 21, remaining 9. Overtime this month: 6 hours, paid with the December "
    "salary. Questions about this payslip: payroll office, room 2.14, extension 233.\n\n"
    "Capital-forming payments: EUR 40.00 per month into the savings contract with the building society. The employer "
    "pays EUR 26.59 of it. Company pension: EUR 100.00 converted from gross pay.\n"
)

FA_CONTRACT_FILL = [
    "مستأجر راه‌پله را در هفته‌هایی که در برنامهٔ ساختمان آمده تمیز نگه می‌دارد و هر خرابی را بی‌درنگ به موجر "
    "اطلاع می‌دهد. موجر ظرف {b} روز پاسخ می‌دهد.",
    "پرداخت‌های این قرارداد با انتقال بانکی انجام می‌شود. پرداخت روزی انجام‌شده به حساب می‌آید که مبلغ به حساب "
    "موجر برسد؛ هزینهٔ انتقال با پرداخت‌کننده است.",
    "مستأجر می‌تواند تابلو و قفسه نصب کند. هنگام تخلیه سوراخ‌ها پر می‌شوند و دیوارها به رنگ روشن تحویل داده می‌شوند.",
    "کلیدها: مستأجر {b} کلید دریافت می‌کند. گم شدن کلید فوراً اطلاع داده می‌شود و موجر می‌تواند در صورت لزوم قفل "
    "را به هزینهٔ مستأجر عوض کند.",
    "زباله به کاغذ، شیشه، بسته‌بندی و زبالهٔ عمومی جدا می‌شود. زبالهٔ حجیم با درخواست از شهرداری جمع‌آوری می‌شود.",
    "مهمان می‌تواند سالانه تا {a} شب بدون اجازهٔ موجر بماند. اقامت طولانی‌تر اجاره به غیر است و اجازهٔ کتبی "
    "می‌خواهد.",
    "دوچرخه در اتاق دوچرخه نگه داشته می‌شود، نه در راه‌پله. کالسکه تا وقتی راه خروج آزاد است در راهرو می‌ماند.",
    "ماشین لباسشویی را متخصص وصل می‌کند. مستأجر مسئول خسارت آبی است که از شلنگِ نادرست وصل‌شده پیش بیاید.",
]
FA_CONTRACT = [
    "مادهٔ ۴. اجاره‌بها. اجاره‌بهای پایهٔ ماهانه ۱۸٬۵۰۰٬۰۰۰ تومان است که تا سومین روز کاری هر ماه پیشاپیش "
    "پرداخت می‌شود. افزون بر آن مستأجر ماهانه ۲٬۱۰۰٬۰۰۰ تومان علی‌الحساب هزینه‌های جاری می‌پردازد.",
    "مادهٔ ۵. ودیعه. مستأجر مبلغ ۵۵۵٬۰۰۰٬۰۰۰ تومان به عنوان ودیعه (رهن) می‌پردازد که در پایان قرارداد بازگردانده "
    "می‌شود.",
    "مادهٔ ۱۱. حیوانات. نگهداری حیوانات کوچک در قفس آزاد است. گربه مجاز است؛ نگهداری سگ به اجازهٔ کتبی موجر "
    "نیاز دارد.",
    "مادهٔ ۱۴. فسخ. مستأجر می‌تواند با سه ماه اطلاع قبلی، به صورت کتبی و تا سومین روز کاری یک ماه، قرارداد را "
    "فسخ کند.",
]
FA_INSURANCE_FILL = [
    "بیمه‌گذار هر تغییری در نوع استفاده از خودرو را ظرف {b} روز اطلاع می‌دهد. اظهار نادرست ممکن است خسارت را کم کند.",
    "پوشش در اروپا و کشورهای کارت سبز معتبر است. برای سفرهای بیش از {a} روز به خارج باید از پیش اطلاع داد.",
    "درجهٔ تخفیف عدم خسارت هر سال در اول دی تعیین می‌شود. خسارتی که بیمه‌گذار ظرف شش ماه بازپرداخت کند درجه را "
    "تغییر نمی‌دهد.",
    "شکستن شیشه بدون فرانشیز پوشش دارد اگر شیشهٔ جلو تعمیر شود و تعویض نشود.",
    "پرداخت‌های بیمه‌گر ظرف {b} روز کاری پس از تسویهٔ خسارت به حسابی که در بیمه‌نامه آمده واریز می‌شود.",
    "خسارت ناشی از هر نوع حیوان در پوشش جزئی است، از جمله جویدن کابل‌ها و شلنگ‌ها.",
]
FA_INSURANCE = [
    "حق بیمه. حق بیمهٔ سالانهٔ شخص ثالث و بدنه ۲۴٬۸۰۰٬۰۰۰ تومان است که در اول دی پرداخت می‌شود.",
    "فرانشیز. در بیمهٔ بدنه سهم بیمه‌گذار از هر خسارت ۳٬۰۰۰٬۰۰۰ تومان است؛ در پوشش جزئی ۱٬۵۰۰٬۰۰۰ تومان.",
    "اعلام خسارت. تصادف را ظرف یک هفته اعلام کنید. شمارهٔ تلفن خسارت ۰۲۱۸۸۷۷۶۶۵۵ است، شبانه‌روزی.",
]
FA_LETTER_FILL = [
    "مودم شما متعلق به نت‌موج است و ظرف {b} روز پس از پایان قرارداد بازگردانده می‌شود.",
    "همهٔ صورت‌حساب‌ها در پرتال مشتریان است. صورت‌حساب کاغذی هر کدام ۵۰٬۰۰۰ تومان هزینه دارد.",
    "کارشناسان ما شنبه تا پنجشنبه از ساعت ۸ تا ۲۰ با شمارهٔ روی صورت‌حساب در دسترس‌اند.",
    "سرعت خط شما به فاصله تا جعبهٔ توزیع بستگی دارد؛ ما {a} درصد آن را تضمین می‌کنیم.",
]
FA_LETTER = [
    "مشترک گرامی، به دلیل افزایش هزینه‌های شبکه، بهای ماهانهٔ طرح نت‌موج ۲۵۰ از اول اسفند ۱۴۰۵ به ۸۹۰٬۰۰۰ "
    "تومان می‌رسد.",
    "شما می‌توانید به دلیل این تغییر تا ۲۵ بهمن ۱۴۰۵ بدون هزینه قرارداد را لغو کنید.",
]
FA_PAYSLIP = (
    "فیش حقوقی آبان ۱۴۰۵\n\nکارمند: سارا محمدی، شمارهٔ پرسنلی ۴۴۷۱. گروه مالیاتی ۳.\n\n"
    "حقوق ناخالص ۸۶٬۵۰۰٬۰۰۰ تومان. کسورات قانونی: مالیات ۷٬۲۴۰٬۰۰۰ تومان، بیمهٔ تأمین اجتماعی ۶٬۰۵۵٬۰۰۰ تومان، "
    "بیمهٔ تکمیلی ۱٬۲۰۰٬۰۰۰ تومان.\n\n"
    "خالص پرداختی ۷۲٬۰۰۵٬۰۰۰ تومان که در ۲۸ آبان ۱۴۰۵ به حساب منتهی به ۰۸۱۵ واریز شد.\n\n"
    "مرخصی: ۳۰ روز، استفاده‌شده ۲۱، باقی‌مانده ۹. اضافه‌کار این ماه: ۶ ساعت که با حقوق آذر پرداخت می‌شود. "
    "پرسش دربارهٔ این فیش: واحد حقوق و دستمزد، اتاق ۲.۱۴، داخلی ۲۳۳.\n\n"
    "پس‌انداز: ماهانه ۲٬۰۰۰٬۰۰۰ تومان به صندوق قرض‌الحسنه. کارفرما ۱٬۰۰۰٬۰۰۰ تومان آن را می‌پردازد. بازنشستگی "
    "تکمیلی: ۳٬۰۰۰٬۰۰۰ تومان از حقوق ناخالص.\n"
)


def documents(lang):
    """{file name: text} of the language ("en" or "fa"), in the sizes of the MSI test (19k, 9k, 6.4k, 2.6k)."""
    if lang == "en":
        return {
            "01-contract.md": _doc("Residential tenancy agreement", EN_CONTRACT, 19000, EN_CONTRACT_FILL, "Section"),
            "02-insurance.md": _doc("Motor insurance policy 2027", EN_INSURANCE, 9000, EN_INSURANCE_FILL, "Clause"),
            "03-letter.md": _doc("NetWave - your tariff from March 2027", EN_LETTER, 6400, EN_LETTER_FILL, "Note"),
            "04-payslip.md": EN_PAYSLIP,
        }
    return {
        "01-contract.md": _doc("قرارداد اجارهٔ مسکونی", FA_CONTRACT, 19000, FA_CONTRACT_FILL, "بند"),
        "02-insurance.md": _doc("بیمه‌نامهٔ خودرو ۱۴۰۶", FA_INSURANCE, 9000, FA_INSURANCE_FILL, "شرط"),
        "03-letter.md": _doc("نت‌موج - طرح شما از اسفند ۱۴۰۵", FA_LETTER, 6400, FA_LETTER_FILL, "نکته"),
        "04-payslip.md": FA_PAYSLIP,
    }


# (question, file with the answer, words of the answer)
QUESTIONS = {
    "en": [
        ("How much rent do I pay each month for the flat?", "01-contract.md", "EUR 1,240"),
        ("How big is the deposit for the apartment?", "01-contract.md", "EUR 3,720"),
        ("May I keep a dog in my flat?", "01-contract.md", "dogs require written consent"),
        ("How long is the notice period if I want to move out?", "01-contract.md", "three months' notice"),
        ("What does the car insurance cost per year?", "02-insurance.md", "EUR 684.20"),
        ("How much do I pay myself when I damage my car?", "02-insurance.md", "deductible of EUR 300"),
        ("Which number do I call after an accident?", "02-insurance.md", "0800 555 0199"),
        ("How much will my internet cost after the price increase?", "03-letter.md", "EUR 44.99"),
        ("Until when can I cancel the internet contract?", "03-letter.md", "15 February 2027"),
        ("What was my net salary in November?", "04-payslip.md", "Net pay EUR 2,914.37"),
        ("Which tax class am I in?", "04-payslip.md", "Tax class III"),
    ],
    "fa": [
        ("اجاره‌بهای ماهانهٔ آپارتمان چقدر است؟", "01-contract.md", "۱۸٬۵۰۰٬۰۰۰"),
        ("ودیعهٔ خانه چقدر است؟", "01-contract.md", "۵۵۵٬۰۰۰٬۰۰۰"),
        ("آیا می‌توانم در خانه سگ نگه دارم؟", "01-contract.md", "نگهداری سگ به اجازهٔ کتبی"),
        ("اگر بخواهم از خانه بروم چند ماه قبل باید خبر بدهم؟", "01-contract.md", "سه ماه اطلاع قبلی"),
        ("بیمهٔ ماشین سالی چقدر هزینه دارد؟", "02-insurance.md", "۲۴٬۸۰۰٬۰۰۰"),
        ("اگر به ماشینم خسارت بزنم چقدر خودم باید بپردازم؟", "02-insurance.md", "۳٬۰۰۰٬۰۰۰"),
        ("بعد از تصادف به چه شماره‌ای زنگ بزنم؟", "02-insurance.md", "۰۲۱۸۸۷۷۶۶۵۵"),
        ("اینترنت من بعد از افزایش قیمت چقدر می‌شود؟", "03-letter.md", "۸۹۰٬۰۰۰"),
        ("تا کی می‌توانم قرارداد اینترنت را لغو کنم؟", "03-letter.md", "۲۵ بهمن ۱۴۰۵"),
        ("حقوق خالص من در آبان چقدر بود؟", "04-payslip.md", "۷۲٬۰۰۵٬۰۰۰"),
        ("گروه مالیاتی من چیست؟", "04-payslip.md", "گروه مالیاتی ۳"),
    ],
}
