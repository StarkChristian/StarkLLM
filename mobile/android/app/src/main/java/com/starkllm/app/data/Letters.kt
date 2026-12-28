package com.starkllm.app.data

import java.time.LocalDate
import java.time.Clock
import java.time.ZonedDateTime
import java.time.temporal.ChronoUnit

/** "soon" in the list: due within a week (deadlines_service.py SOON_DAYS) */
const val SOON_DAYS = 7

/** the phone's clock; only the screen tests replace it, to show the demo data on its own day */
internal var phoneClock: Clock = Clock.systemDefaultZone()

/**
 * The phone's clock in its own time zone: the one source of "today" for the Today header (date and greeting) and the
 * deadlines' states (#668: near midnight in UTC the header said 15 Dec, "Good evening", while the deadlines, counted in
 * the PC's time zone, said "due today" for 16 Dec).
 */
fun phoneNow(clock: Clock = phoneClock): ZonedDateTime = ZonedDateTime.now(clock)

fun phoneToday(clock: Clock = phoneClock): LocalDate = phoneNow(clock).toLocalDate()

/** overdue, today, soon or upcoming, [days] after today (deadlines_service.py _state) */
fun stateOf(days: Int): String = when {
    days < 0 -> "overdue"
    days == 0 -> "today"
    days <= SOON_DAYS -> "soon"
    else -> "upcoming"
}

/**
 * The deadline as seen on [today]: its days and state counted from its date, as the PC counts them, so that the list
 * agrees with the Today header and a list kept on the phone (offline, the widget) does not stay at yesterday's "today".
 * A date the phone cannot read keeps what the PC said.
 */
fun Deadline.onDay(today: LocalDate): Deadline {
    val day = runCatching { LocalDate.parse(date.trim()) }.getOrNull() ?: return this
    val days = ChronoUnit.DAYS.between(today, day).toInt()
    return copy(days = days, state = stateOf(days))
}

fun onDay(all: List<Deadline>, today: LocalDate = phoneToday()): List<Deadline> = all.map { it.onDay(today) }

/**
 * How urgent a deadline is, from its state (deadlines_service.py: overdue, today, soon = within a week, upcoming). The
 * state is counted on the phone from the deadline's date ([onDay]), in the phone's own time zone (#668).
 */
enum class Urgency { OVERDUE, THIS_WEEK, LATER, DONE }

fun urgencyOf(d: Deadline): Urgency = when {
    d.done -> Urgency.DONE
    d.state == "overdue" -> Urgency.OVERDUE
    d.state == "today" || d.state == "soon" -> Urgency.THIS_WEEK
    else -> Urgency.LATER
}

/**
 * A new document on the home card: "sender · kind · amount" as the PC read them from the letter. The amount is the
 * letter's own amount (letter_amount), else the amount of one of its deadlines; a suspicious letter shows none
 * (an older PC sends no letter_amount). The file name only when the PC found neither sender
 * nor kind (a photo, a note, a letter not read yet). [kind] is the kind already in the app's language, or null.
 * In Persian and Arabic each part is a Unicode isolate (Words.parts): a German sender and a euro amount keep their order.
 */
fun documentSummary(doc: RecentDocument, kind: String?, deadlines: List<Deadline>, locale: java.util.Locale = java.util.Locale.ROOT): String {
    // a suspicious letter's amount is what the scam asks for: it is not shown as something to pay
    val amount = if (doc.suspicious) null else doc.askedAmount?.trim()?.takeIf { it.isNotEmpty() }
        ?: doc.letterAmount?.trim()?.takeIf { it.isNotEmpty() }
        ?: deadlines.firstOrNull { d ->
            d.filename == doc.filename && !d.amount.isNullOrBlank() &&
                (doc.workspaceId == null || d.workspaceId == null || d.workspaceId == doc.workspaceId)
        }?.amount?.trim()
    val shown = amount?.let { com.starkllm.app.ui.Words.amount(it, locale) }
    val sender = doc.sender?.trim()?.takeIf { it.isNotEmpty() }
    if (sender == null && kind == null) return com.starkllm.app.ui.Words.parts(listOfNotNull(doc.filename.ifBlank { null }, shown), locale)
    return com.starkllm.app.ui.Words.parts(listOfNotNull(sender, kind, shown), locale)
}

/** The kinds of letters the PC knows (facts_service.py TYPES), as in the desktop app's inbox (Inbox.jsx TYPE_LABEL) */
val LETTER_KINDS = listOf(
    "debt_collection", "reminder", "fine", "tax_notice", "payslip", "termination", "statement", "invoice", "job_offer",
    "contract", "invitation", "medical", "price_change", "rent_increase", "payment_notice", "notice", "insurance",
    "prize", "message",
)

/** The warning a new document gets on the phone, from the PC's flags: a scam first, then a hidden note to AI */
enum class LetterWarning { SCAM, CHECK }

fun letterWarning(doc: RecentDocument): LetterWarning? = when {
    doc.suspicious -> LetterWarning.SCAM
    doc.aiNote -> LetterWarning.CHECK
    else -> null
}
