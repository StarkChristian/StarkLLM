package com.starkllm.app.data

/**
 * How urgent a deadline is, from the state the PC gave it (deadlines_service.py: overdue, today, soon = within a week,
 * upcoming). The phone never counts days itself: its clock or time zone could differ from the PC's.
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
    val sender = doc.sender?.trim()?.takeIf { it.isNotEmpty() }
    if (sender == null && kind == null) return com.starkllm.app.ui.Words.parts(listOfNotNull(doc.filename.ifBlank { null }, amount), locale)
    return com.starkllm.app.ui.Words.parts(listOfNotNull(sender, kind, amount), locale)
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
