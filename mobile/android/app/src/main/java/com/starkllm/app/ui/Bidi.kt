package com.starkllm.app.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection

/**
 * Texts the PC sends (a chat title, a file name, a workspace or PC name) put into a line of the app, and the direction of
 * the blocks of an answer (#652). As the iOS app does it (StarkCore Bidi.swift, AnswerDirection.firstStrong):
 *
 * - a text of the PC inside a line of the app is isolated (FSI ... PDI, unseen and not spoken), so it keeps the order of
 *   its own first letter: "07_rechnung_de.txt" does not become "rechnung_de.txt_07" and "Which deadlines…?" keeps its
 *   question mark at its end in a Persian or Arabic line;
 * - every block of an answer (paragraph, list item, heading, quote) is laid out in the direction of its first letter, so
 *   an English list in the Persian interface has its bullets on the left.
 */
object Bidi {
    const val FSI = "\u2068"
    const val PDI = "\u2069"
    private val MARKS = setOf(0x200E, 0x200F, 0x2066, 0x2067, 0x2068, 0x2069)

    /** Hebrew, Arabic, Syriac, Thaana, NKo, Samaritan, Mandaic and their presentation forms (as StarkCore) */
    fun isRightToLeft(cp: Int): Boolean = cp in 0x0590..0x08FF || cp in 0xFB1D..0xFDFF || cp in 0xFE70..0xFEFC

    /** true: the first letter is right to left; false: left to right; null: no letter (digits, signs only) */
    fun firstStrongRtl(text: String): Boolean? {
        var i = 0
        while (i < text.length) {
            val cp = text.codePointAt(i)
            if (Character.isLetter(cp)) return isRightToLeft(cp)
            i += Character.charCount(cp)
        }
        return null
    }

    /** the text laid out by itself, in the direction of its first letter */
    fun isolated(text: String): String = if (text.isEmpty()) text else FSI + text + PDI

    /** the pieces in a row, each isolated */
    fun joined(parts: List<String>, separator: String = " · "): String = parts.joinToString(separator) { isolated(it) }

    /**
     * A quotation: “...” around a left-to-right one, «...» around a right-to-left one, the whole isolated, so the
     * marks stay at its two ends in a line of either direction
     */
    fun quoted(text: String): String =
        isolated(if (firstStrongRtl(text) == true) "\u00AB$text\u00BB" else "\u201C$text\u201D")

    /**
     * A text of the PC for a line of the app: isolated where it could be reordered, that is in a right-to-left interface,
     * or when it begins with a right-to-left letter. A left-to-right text in a left-to-right interface stays as it is.
     */
    fun forUi(text: String, rtlUi: Boolean): String =
        if (text.isNotBlank() && (rtlUi || firstStrongRtl(text) == true)) isolated(text) else text

    /** the text without direction marks and isolates (to compare or to copy) */
    fun plain(text: String): String = buildString(text.length) {
        var i = 0
        while (i < text.length) {
            val cp = text.codePointAt(i)
            if (cp !in MARKS) appendCodePoint(cp)
            i += Character.charCount(cp)
        }
    }

    /** The direction of a whole answer: its first letter; an answer of digits and signs only takes the interface's */
    fun answerRtl(text: String, rtlUi: Boolean): Boolean = firstStrongRtl(text) ?: rtlUi

    /** The direction of one block of an answer: its own first letter, else the answer's ("2025:" under a Persian heading) */
    fun blockRtl(text: String, answerRtl: Boolean): Boolean = firstStrongRtl(text) ?: answerRtl
}

/** [Bidi.forUi] for the interface the text is shown in */
@Composable
internal fun bidi(text: String): String = Bidi.forUi(text, LocalLayoutDirection.current == LayoutDirection.Rtl)
