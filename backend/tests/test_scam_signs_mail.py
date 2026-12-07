"""Signs of the common scams of e-mails and text messages (2.8.1): a login to "keep" an account, a warning of a strange
sign-in, a prize to claim, a parcel held for a fee. Each part alone is common in genuine mail, so only a combination
reaches the threshold. All texts are invented for these tests."""
import pytest

from app.services.document_checks import SCAM_THRESHOLD, scam_signs


def points(text: str) -> int:
    return sum(s["weight"] for s in scam_signs(text))


def signs(text: str):
    return {s["sign"] for s in scam_signs(text)}


SCAMS = {
    "en-login": ("Security notice. Your account will be suspended today. Click here to verify your account and keep "
                 "your access.", {"account_threat", "login_request"}),
    "en-mailbox": ("Dear user, your mailbox is almost full and incoming messages are on hold. Follow the link below "
                   "to upgrade your mailbox within 24hrs or it will be permanently disabled.", {"account_threat"}),
    "en-signin": ("We detected unusual sign-in activity. For your protection your account has been limited. Log in "
                  "to your account to restore full access.", {"signin_alarm", "account_threat", "login_request"}),
    "de-login": ("Sehr geehrte Kundin, Ihr Konto wurde vorübergehend gesperrt. Bitte bestätigen Sie Ihre Daten "
                 "innerhalb von 24 Stunden über den folgenden Link.", {"account_threat", "login_request"}),
    "fr-login": ("Votre compte sera suspendu. Veuillez vérifier votre compte en cliquant sur le lien.",
                 {"account_threat", "login_request"}),
    "es-login": ("Su cuenta ha sido suspendida. Verifique su cuenta para evitar la cancelación.",
                 {"account_threat", "login_request"}),
    "it-login": ("Il tuo account è stato sospeso. Verifica il tuo account per riattivarlo.",
                 {"account_threat", "login_request"}),
    "tr-login": ("Hesabınız askıya alındı. Lütfen hesabınızı hemen doğrulayın.", {"account_threat", "login_request"}),
    "en-prize-sms": ("Congratulations! You have won a £1000 cash prize. To claim, call 09012345678 now.",
                     {"prize_win"}),
    "de-prize": ("Herzlichen Glückwunsch! Sie haben bei unserer Verlosung 50.000 Euro gewonnen. Rufen Sie uns an "
                 "unter 0900 1234567.", {"prize_win"}),
    "fa-parcel": ("مرسوله شما توقیف شد. لطفاً عوارض گمرکی را تا ۲۴ ساعت دیگر پرداخت کنید: https://parcel-help.top/pay",
              {"parcel_fee", "payment_link"}),
    "en-parcel": ("Your package is on hold due to an unpaid customs fee of 1.99 EUR.\nPay now: "
                  "https://parcel-help.top/pay", {"parcel_fee", "payment_link"}),
    "de-parcel": ("Ihr Paket konnte nicht zugestellt werden. Bitte zahlen Sie die Zollgebühr von 2,99 EUR innerhalb "
                  "von 24 Stunden.", {"parcel_fee", "urgency"}),
}


@pytest.mark.parametrize("name", sorted(SCAMS))
def test_common_mail_scams_warn(name):
    text, expected = SCAMS[name]
    assert points(text) >= SCAM_THRESHOLD, (name, scam_signs(text))
    assert expected <= signs(text), (name, scam_signs(text))


GENUINE = {
    # a real security notice tells of a new sign-in and offers to secure the account
    "new-sign-in": ("New sign-in to your account. We noticed a new sign-in to your account on a Windows device. If "
                    "this was you, you don't need to do anything. If not, we'll help you secure your account."),
    "confirm-address": ("Welcome! Please confirm your email address to finish creating your account. Click the "
                        "button below to confirm."),
    "bank-advice": ("Important: we will never ask you to confirm your password or verify your account by e-mail. "
                    "Your account was closed on 3 March as you requested."),
    "card-blocked-de": ("Sehr geehrter Herr Beispiel, wie gewünscht haben wir Ihre Karte sofort gesperrt. Ihre neue "
                        "Karte erhalten Sie in wenigen Tagen."),
    "parcel-pickup-de": ("Ihre Sendung konnte nicht zugestellt werden. Sie liegt ab morgen in der Filiale zur "
                         "Abholung bereit."),
    "customs-notice-fa": ("مرسوله شما به گمرک رسیده است. برای پیگیری با اداره گمرک تماس بگیرید."),
    "payment-failed": ("We couldn't process your payment. Please update your payment details to keep watching."),
    "quiz-sms": "Win a weekend for two in our weekly quiz! Reply with your answer by Friday.",
    "won-game": "Haha you won the game again, see you on Sunday",
}


@pytest.mark.parametrize("name", sorted(GENUINE))
def test_genuine_mail_with_one_part_does_not_warn(name):
    text = GENUINE[name]
    assert points(text) < SCAM_THRESHOLD, (name, scam_signs(text))


def test_a_denied_request_is_no_sign():
    assert "login_request" not in signs("We will never ask you to verify your account by e-mail.")
