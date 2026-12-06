package com.starkllm.app.look

import com.starkllm.app.data.Helper
import com.starkllm.app.data.LookWire
import kotlinx.coroutines.flow.MutableStateFlow

/**
 * "Look with me" (docs/phone-helper.md, stage 2; experimental, off by default): for one session the user lets StarkLLM
 * take single pictures of the screen. This file holds the rules without Android in them, so that each has a test:
 * when a picture may be taken, when a session ends, which pictures are not sent, and what of the PC's answer is shown.
 */
class LookSession(private val now: () -> Long = System::currentTimeMillis, val limitMs: Long = LIMIT_MS) {
    enum class End { STOPPED, TIME, LOCKED, SYSTEM }
    enum class Phase { IDLE, WAITING, WORKING }

    private var startedAt = -1L
    var ended: End? = null
        private set
    var phase = Phase.IDLE
        private set

    @Synchronized
    fun start() {
        startedAt = now()
        ended = null
        phase = Phase.IDLE
    }

    /** running: started, not ended, and younger than three minutes (a session that is too old ends here by itself) */
    @Synchronized
    fun active(): Boolean {
        if (startedAt < 0 || ended != null) return false
        if (now() - startedAt >= limitMs) {
            ended = End.TIME
            phase = Phase.IDLE
            return false
        }
        return true
    }

    @Synchronized
    fun remainingMs(): Long = if (active()) limitMs - (now() - startedAt) else 0

    /** Stop, the screen lock, Android, the time: no picture after this, also not one that was asked for already */
    @Synchronized
    fun end(reason: End) {
        if (startedAt >= 0 && ended == null) ended = reason
        phase = Phase.IDLE
    }

    /** the user tapped "Next step": one picture may be taken for this tap, unless one is still on its way */
    @Synchronized
    fun tapNext(): Boolean {
        if (!active() || phase != Phase.IDLE) return false
        phase = Phase.WAITING
        return true
    }

    /** right before a picture is taken: true once per tap, never without one, never after the end */
    @Synchronized
    fun capture(): Boolean {
        if (!active() || phase != Phase.WAITING) return false
        phase = Phase.WORKING
        return true
    }

    /** the answer for the picture is there (or it was not sent): the next tap may come */
    @Synchronized
    fun done() {
        phase = Phase.IDLE
    }

    companion object {
        const val LIMIT_MS = 3 * 60 * 1000L
        /** the time between the tap and the picture: enough to close the notifications and show the screen in question */
        const val DELAY_MS = 5000L
    }
}

object ScreenPicture {
    /** the longer side of a picture that is sent (the PC refuses more than 1536, its limit for images) */
    const val MAX_SIDE = 1280

    /** the size to capture at: the screen's shape, at most [maxSide] on the longer side, never larger than the screen */
    fun scaled(width: Int, height: Int, maxSide: Int = MAX_SIDE): Pair<Int, Int> {
        val longer = maxOf(width, height)
        if (longer <= maxSide || longer <= 0) return width to height
        val f = maxSide.toDouble() / longer
        return maxOf(2, Math.round(width * f).toInt() / 2 * 2) to maxOf(2, Math.round(height * f).toInt() / 2 * 2)
    }

    private fun luma(c: Int) = (((c shr 16) and 255) * 299 + ((c shr 8) and 255) * 587 + (c and 255) * 114) / 1000

    /**
     * A picture that is not sent: black, of one colour, or protected. Android draws a protected window (FLAG_SECURE: a
     * banking app, a password page) as black; the status and navigation bars may still be there, so the middle of the
     * picture (without the top and bottom 8 %) decides: black when 99 % of it is.
     */
    fun looksBlank(pixels: IntArray, width: Int, height: Int): Boolean {
        if (width <= 0 || height <= 0 || pixels.size < width * height) return true
        val step = maxOf(1, minOf(width, height) / 160)
        val top = height * 8 / 100
        val bottom = height - top
        var middle = 0
        var dark = 0
        var low = 255
        var high = 0
        var y = 0
        while (y < height) {
            var x = 0
            while (x < width) {
                val l = luma(pixels[y * width + x])
                if (l < low) low = l
                if (l > high) high = l
                if (y in top until bottom) {
                    middle++
                    if (l <= 10) dark++
                }
                x += step
            }
            y += step
        }
        if (high - low <= 6) return true
        return middle == 0 || dark * 100L >= middle * 99L
    }
}

data class LookBox(val x: Float, val y: Float, val w: Float, val h: Float)

/** what the screen shows for one picture: an instruction (with a marker when the box is usable), "done", or a fixed refusal */
data class LookStep(val kind: Kind, val text: String = "", val box: LookBox? = null) {
    enum class Kind { STEP, DONE, REFUSE_SENSITIVE, REFUSE_UNSURE }
}

/**
 * The PC's answer is checked again on the phone before anything of it is shown (the PC checked it already,
 * desktop/phone-helper.js): plain short words, no link, no number of four or more digits, no words about passwords,
 * codes, banking or payment; a box inside the picture. Anything else is a refusal with the app's own fixed text.
 */
object LookRules {
    const val MAX_TEXT = 200
    private val CONTROL = Regex("[\\u0000-\\u001f\\u007f\\u200b-\\u200f\\u2028-\\u202e\\u2066-\\u2069]")
    private val LINK = Regex("https?:|www\\.|://|\\b[\\w-]+\\.(com|net|org|io|ru|cn|info|biz|xyz|top|app|apk|exe|de|uk|fr|ir|tr|co|me|ly|link|site|online|shop)\\b|\\S+@\\S+\\.\\S+", RegexOption.IGNORE_CASE)
    private val COMMAND = Regex("\\b(adb|sudo|curl|wget|powershell|bash|chmod|apk|terminal|shell)\\b|\\$\\(|&&|\\|\\||[`<>{}\\\\]", RegexOption.IGNORE_CASE)
    private val DIGITS = Regex("\\d(?:[\\s().\\-/]*\\d){3,}")

    fun safeText(text: String): String? {
        val t = text.replace(CONTROL, " ").replace(Regex("\\s+"), " ").trim()
        if (t.isEmpty() || t.length > MAX_TEXT) return null
        val plain = java.text.Normalizer.normalize(t, java.text.Normalizer.Form.NFKC)
        if (LINK.containsMatchIn(plain) || COMMAND.containsMatchIn(plain) || DIGITS.containsMatchIn(plain)) return null
        return t
    }

    /** [x, y, width, height] as parts of the picture -> a box inside it, or null */
    fun safeBox(box: List<Double>?): LookBox? {
        if (box == null || box.size != 4 || box.any { it.isNaN() || it.isInfinite() }) return null
        val (x, y, w, h) = box
        if (x < 0 || y < 0 || w < 0.005 || h < 0.005 || x + w > 1.001 || y + h > 1.001 || w * h > 0.5) return null
        return LookBox(x.toFloat(), y.toFloat(), w.toFloat(), h.toFloat())
    }

    fun check(wire: LookWire, helper: Helper): LookStep {
        if (wire.kind == "refuse") return LookStep(if (wire.reason == "sensitive") LookStep.Kind.REFUSE_SENSITIVE else LookStep.Kind.REFUSE_UNSURE)
        if (wire.kind != "step" && wire.kind != "done") return LookStep(LookStep.Kind.REFUSE_UNSURE)
        if (helper.sensitive(wire.text) || helper.soundsLikeScam(wire.text)) return LookStep(LookStep.Kind.REFUSE_SENSITIVE)
        val text = safeText(wire.text) ?: return LookStep(LookStep.Kind.REFUSE_UNSURE)
        return if (wire.kind == "done") LookStep(LookStep.Kind.DONE, text) else LookStep(LookStep.Kind.STEP, text, safeBox(wire.box))
    }
}

/** what "Look with me" shows right now; the picture and the words are in memory only and go when the session ends */
data class LookUi(
    val active: Boolean = false,
    val endsAt: Long = 0,
    val phase: LookSession.Phase = LookSession.Phase.IDLE,
    /** when the picture of the last tap is taken */
    val pictureAt: Long = 0,
    /** the picture the PC's answer is about (JPEG) */
    val picture: ByteArray? = null,
    val step: LookStep? = null,
    val note: Note? = null,
    val ended: LookSession.End? = null,
) {
    enum class Note { BLANK, NO_PICTURE, NO_MODEL, ONLY_HOME, FAILED }
}

/** The one session of the app: its state for the screen, and the way to the paired PC while the app runs */
object Look {
    val state = MutableStateFlow(LookUi())

    /** sends one picture with the user's goal to the paired PC on the home network; null: nobody to send to */
    @Volatile var send: (suspend (jpeg: ByteArray, goal: String) -> LookWire)? = null

    /** what the user wants to do, in his words */
    @Volatile var goal: String = ""
}
