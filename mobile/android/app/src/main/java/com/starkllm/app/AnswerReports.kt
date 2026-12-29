package com.starkllm.app

import com.starkllm.app.data.AnswerReport
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.Reported
import com.starkllm.app.data.StarkApi
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update

/**
 * Reporting an answer, the part of [AppViewModel] for it (owner's choice of 26 Dec 2026: "PC + optional send"). The
 * report is kept on the user's own PC with the answer, and nothing goes anywhere else. Sending a report to StarkLLM as
 * well waits for a server to receive it ([SEND_TO_STARKLLM], off). [launch] runs something for the PC in use.
 */
internal class AnswerReports(
    private val state: MutableStateFlow<UiState>,
    private val api: () -> StarkApi?,
    private val launch: (suspend CoroutineScope.() -> Unit) -> Job,
    private val failed: (Exception) -> Unit,
    /** reads the open chat again from the PC */
    private val reread: suspend (StarkApi, Int) -> Unit,
) {
    /** reason: one of [REASONS]; note: the user's own words, may be empty */
    fun report(line: ChatLine, reason: String, note: String) {
        if (reason !in REASONS) return
        mark(line, AnswerReport(reason, cut(note.trim()).ifEmpty { null }))
    }

    fun takeBack(line: ChatLine) = mark(line, null)

    /** from the report sheet: a reason reports the answer, none takes the report back */
    fun answer(line: ChatLine, reason: String?, note: String) = if (reason == null) takeBack(line) else report(line, reason, note)

    private fun mark(line: ChatLine, report: AnswerReport?) {
        val id = line.id ?: return
        val a = api() ?: return
        launch {
            try {
                when (a.reportAnswer(id, report)) {
                    Reported.DONE -> state.update { s ->
                        s.copy(lines = s.lines.map { if (it.id == id) it.copy(reported = report != null, report = report) else it },
                            info = Info(if (report != null) R.string.report_marked else R.string.report_taken_back))
                    }
                    Reported.PC_CANNOT -> state.update { it.copy(info = Info(R.string.report_pc_too_old)) }
                    Reported.GONE -> {
                        // deleted on the PC meanwhile: the chat as it is there now
                        state.update { it.copy(info = Info(R.string.report_gone)) }
                        (state.value.screen as? Screen.Chat)?.chatId?.let { chat -> runCatching { reread(a, chat) } }
                    }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                failed(e)
            }
        }
    }

    companion object {
        val REASONS = listOf("offensive", "wrong", "other")
        /** the longest note the phone sends, in code points (the PC takes no more) */
        const val NOTE_MAX = 500

        /** at most [NOTE_MAX] characters, never half of one */
        fun cut(note: String): String = whole(note, NOTE_MAX)

        /**
         * At most [max] characters counted as Unicode code points (an emoji is one, as on the iPhone and in Python on the
         * computer), so every side counts the same; never half of one.
         */
        fun whole(s: String, max: Int): String =
            if (s.codePointCount(0, s.length) <= max) s else s.substring(0, s.offsetByCodePoints(0, max))
        /**
         * Also send a report to StarkLLM, after the user saw the exact text and chose it. Off until a server receives
         * reports; it then needs its row in docs/privacy-network.md, the Data safety and App Privacy answers and the
         * network guard (plan: side-session note line-e-report-answer-design.md).
         */
        const val SEND_TO_STARKLLM = false

        /** the longest answer (and question) that goes with a report sent to StarkLLM, in code points */
        const val ANSWER_MAX = 8000

        /**
         * The text a report sent to StarkLLM would carry, exactly as the sheet shows it before the user sends: the
         * reason, the user's note, the question only when the user ticked it, the answer and the app's version. No
         * other part of the chat, no name of the computer or the phone, no token.
         */
        fun sendText(answer: String, reason: String, note: String, appVersion: String, question: String? = null): String = buildString {
            append("reason: ").append(reason).append('\n')
            cut(note.trim()).takeIf { it.isNotEmpty() }?.let { append("note: ").append(it).append('\n') }
            question?.trim()?.takeIf { it.isNotEmpty() }?.let { append("question: ").append(whole(it, ANSWER_MAX)).append('\n') }
            append("answer: ").append(whole(answer, ANSWER_MAX)).append('\n')
            append("app: StarkLLM for Android ").append(appVersion)
        }
    }
}
