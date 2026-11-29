package com.starkllm.app.data

import kotlinx.coroutines.delay

/** How following an answer ended (AnswerWatch.follow) */
enum class AnswerEnd {
    /** the answer is complete and saved */
    COMPLETE,
    /** stopped early (Stop, a new question in the chat, the PC's time limit): what was written is saved */
    STOPPED,
    /** the model failed partway: what was written is saved */
    ERROR,
    /** the PC knows of no recent answer (it was restarted): the saved messages are all there is */
    UNKNOWN,
    /** still being written, but nothing changed for [AnswerWatch.QUIET_MS]: fetched again when the chat is opened again */
    GAVE_UP,
    /** the user left the chat: fetched again when it is opened again */
    LEFT,
    /** an older PC that does not say whether an answer is being written: the app does as before */
    OLD_PC,
}

/**
 * The PC writes every answer to the end and saves it, even when the phone lost the connection or left the app (the PC's
 * docs/phone-answer-api.md). Closing the connection no longer stops an answer, and a stream that ended is not yet a
 * finished answer: only the chat on the PC says so (answer_status "complete").
 */
object AnswerWatch {
    /** while an answer is being written, the chat is fetched again this often */
    const val POLL_MS = 2_000L
    /** fetching ends after this long without a change in the growing answer */
    const val QUIET_MS = 120_000L

    /** an older PC: its chat says nothing about answers being written */
    fun oldPc(s: Session): Boolean = s.generating == null

    /**
     * The answer has arrived: complete. A cut-off stream (the PC still writing it, or stopped, or failed) has not. On an
     * older PC the end of the stream counts, as before.
     */
    fun arrived(s: Session): Boolean = oldPc(s) || (s.generating == false && s.answerStatus == "complete")

    fun endOf(s: Session): AnswerEnd = when {
        oldPc(s) -> AnswerEnd.OLD_PC
        s.answerStatus == "complete" -> AnswerEnd.COMPLETE
        s.answerStatus == "stopped" -> AnswerEnd.STOPPED
        s.answerStatus == "error" -> AnswerEnd.ERROR
        else -> AnswerEnd.UNKNOWN
    }

    /**
     * Fetches the chat, and while the PC is still writing its answer, again every [POLL_MS]; [onUpdate] gets every
     * fetch (the last message is then the growing answer). Ends with the final state, after [QUIET_MS] without a change
     * of the growing text, or when [wanted] turns false (the user left the chat). A failed fetch throws.
     */
    suspend fun follow(
        fetch: suspend () -> Session,
        onUpdate: (Session) -> Unit = {},
        wanted: () -> Boolean = { true },
        now: () -> Long = System::currentTimeMillis,
        sleep: suspend (Long) -> Unit = { delay(it) },
    ): AnswerEnd {
        var s = fetch()
        onUpdate(s)
        if (oldPc(s)) return AnswerEnd.OLD_PC
        var growing = s.messages.lastOrNull()?.content
        var changedAt = now()
        while (s.generating == true) {
            if (now() - changedAt >= QUIET_MS) return AnswerEnd.GAVE_UP
            sleep(POLL_MS)
            if (!wanted()) return AnswerEnd.LEFT
            s = fetch()
            onUpdate(s)
            val text = s.messages.lastOrNull()?.content
            if (text != growing) {
                growing = text
                changedAt = now()
            }
        }
        return endOf(s)
    }
}
