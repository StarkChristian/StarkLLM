package com.starkllm.app.data

import android.content.Context
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer

/**
 * A question asked while the PC could not be reached. It waits on this phone, encrypted (KeystoreBox), and goes to
 * the same PC when it answers again; the user can cancel it. It is never sent anywhere else.
 */
@Serializable
data class QueuedQuestion(
    val id: String,
    /** the PC it was asked of (Link.id): it is sent only there */
    val pcId: String,
    val workspaceId: Int,
    val workspaceName: String = "",
    /** the chat it was asked in; null: a new chat */
    val chatId: Int? = null,
    val text: String,
    val model: String? = null,
    val useKnowledgeBase: Boolean = false,
    val useWebSearch: Boolean = false,
    val language: String? = null,
    val askedAt: Long = 0,
    /**
     * not sent again on its own: the PC refused it (the workspace is gone, the phone may no longer ask), or its sending
     * was interrupted ([interrupted]). The user can send it again by hand ([QuestionQueue.sendAgain]).
     */
    val failed: Boolean = false,
    /** being sent right now; stored before the request starts, so that an app that ends meanwhile knows it on its next start */
    val sending: Boolean = false,
    /** failed because the request went out (completely, or the app ended while sending): the PC may have it already */
    val interrupted: Boolean = false,
    /**
     * it went to the PC, but the connection broke before the answer was in (Problem.SENT): never sent again. The PC
     * finishes the answer on its own; the app shows it when the PC can be reached again.
     */
    val sent: Boolean = false,
    /**
     * asked in a new chat that had no number yet: the mark of that open chat (Screen.Chat.nonce). Its questions go into
     * one chat: the first number the PC names is written into all of them ([QuestionQueue.named]).
     */
    val newChat: Long? = null,
)

@Serializable
private data class SealedQueue(val c: String, val iv: String)

/** The waiting questions, oldest first; at most [MAX]. Storage and encryption are given, so a test can run it on the JVM. */
class QuestionQueue(
    private val read: () -> String?,
    /** false: it could not be written (no free space) */
    private val write: (String?) -> Boolean,
    private val box: Box,
) {
    private val list = ListSerializer(QueuedQuestion.serializer())
    /** the new chats (their marks) that got their number since the app started; marks are random, one is never used twice */
    private val numbers = mutableMapOf<Long, Int>()

    fun all(): List<QueuedQuestion> {
        val raw = read() ?: return emptyList()
        return runCatching {
            val sealed = json.decodeFromString(SealedQueue.serializer(), raw)
            json.decodeFromString(list, box.open(sealed.c, sealed.iv))
        }.getOrDefault(emptyList())     // a key that is gone (the phone was reset): nothing can be read, nothing is sent
    }

    fun forPc(pcId: String): List<QueuedQuestion> = all().filter { it.pcId == pcId }

    /** the questions of this PC that are sent on their own: only those that never started to be sent (and not failed) */
    fun toSend(pcId: String): List<QueuedQuestion> = forPc(pcId).filter { !it.failed && !it.sent && !it.sending }

    /** the questions of this PC that went out while the connection broke: their answers are fetched, never asked again */
    fun sentTo(pcId: String): List<QueuedQuestion> = forPc(pcId).filter { it.sent }

    /** whether a question was kept, and why not */
    enum class Added { KEPT, FULL, NOT_WRITTEN }

    @Synchronized
    fun add(question: QueuedQuestion): Added {
        // the chat may have got its number while this question was tried
        val q = if (question.chatId != null) question else question.copy(chatId = question.newChat?.let { numbers[it] })
        val now = all()
        if (now.size >= MAX) return Added.FULL
        val before = read()
        val kept = runCatching { save(now + q) }.getOrDefault(false)
        if (kept) return Added.KEPT
        // Android's preferences hold a value they could not store until the app ends: it must not look kept
        runCatching { write(before) }
        return Added.NOT_WRITTEN
    }

    /**
     * The PC named the chat of a question that was asked in the new chat with this mark: its other questions go there too,
     * also the failed ones (sent again by hand). The first number stays. True: this was the first.
     */
    @Synchronized
    fun named(mark: Long, chatId: Int): Boolean {
        if (mark in numbers) return false
        numbers[mark] = chatId
        val now = all()
        if (now.any { it.newChat == mark && it.chatId == null }) save(now.map { if (it.newChat == mark && it.chatId == null) it.copy(chatId = chatId) else it })
        return true
    }

    @Synchronized
    fun remove(id: String): Boolean = save(all().filter { it.id != id })

    @Synchronized
    fun markFailed(id: String) = save(all().map { if (it.id == id) it.copy(failed = true) else it })

    /** it went out, but the PC does not have it, or it is not known: the user may send it again by hand */
    @Synchronized
    fun markInterrupted(id: String) = save(all().map { if (it.id == id) it.copy(sending = false, sent = false, failed = true, interrupted = true) else it })

    /**
     * On the app's start: a question still marked as being sent was being sent when the app ended. It may have reached
     * the PC, so it is never sent again on its own: it is failed, and the user may send it again by hand.
     */
    @Synchronized
    fun failInterrupted() {
        val now = all()
        if (now.none { it.sending }) return
        save(now.map { if (it.sending) it.copy(sending = false, failed = true, interrupted = true) else it })
    }

    /** "Send again" (by hand) on a failed question: it goes back into the automatic queue, once */
    @Synchronized
    fun sendAgain(id: String) =
        save(all().map { if (it.id == id && it.failed) it.copy(failed = false, interrupted = false, sending = false) else it })

    /**
     * Sends one waiting question with [attempt]. Its state is stored as "sending" before the request starts; then:
     * answered: it leaves the queue; not sent (the PC could not be reached before anything went out): it stays in the
     * automatic queue; sent but broken off: failed, never sent again on its own; refused by the PC: failed. When the app
     * ends during [attempt], it stays "sending" and [failInterrupted] makes it failed on the next start.
     */
    suspend fun send(q: QueuedQuestion, attempt: suspend (QueuedQuestion) -> Outcome): Outcome {
        update(q.id) { it.copy(sending = true) }
        val outcome = attempt(q)
        when (outcome) {
            Outcome.ANSWERED -> remove(q.id)
            Outcome.NOT_SENT -> update(q.id) { it.copy(sending = false) }
            Outcome.INTERRUPTED -> update(q.id) { it.copy(sending = false, failed = true, interrupted = true) }
            Outcome.REFUSED -> update(q.id) { it.copy(sending = false, failed = true) }
        }
        return outcome
    }

    /** how one try of [send] ended */
    enum class Outcome { ANSWERED, NOT_SENT, INTERRUPTED, REFUSED }

    // the PC names a chat on the thread that reads its answer, while the user may cancel or ask: one change at a time
    @Synchronized
    private fun update(id: String, change: (QueuedQuestion) -> QueuedQuestion) = save(all().map { if (it.id == id) change(it) else it })

    /** the PC was unpaired: its questions are dropped */
    @Synchronized
    fun removePc(pcId: String) = save(all().filter { it.pcId != pcId })

    private fun save(items: List<QueuedQuestion>): Boolean {
        if (items.isEmpty()) return write(null)
        val (c, iv) = box.seal(json.encodeToString(list, items))
        return write(json.encodeToString(SealedQueue.serializer(), SealedQueue(c, iv)))
    }

    companion object {
        const val MAX = 20

        fun of(context: Context): QuestionQueue {
            val prefs = context.getSharedPreferences("queue", Context.MODE_PRIVATE)
            return QuestionQueue(
                read = { prefs.getString("questions", null) },
                write = { v -> prefs.edit().apply { if (v == null) remove("questions") else putString("questions", v) }.commit() },
                box = KeystoreBox("starkllm_queue"),
            )
        }
    }
}
