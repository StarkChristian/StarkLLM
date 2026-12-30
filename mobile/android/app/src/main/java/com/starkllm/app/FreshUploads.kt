package com.starkllm.app

import com.starkllm.app.data.ChatRequest

/** the engine takes at most this many (backend chat.py, fresh_document_ids) */
internal const val MAX_FRESH_DOCUMENTS = 20

/**
 * Documents attached in a chat's message box (the attach sheet) since that chat's last answer, by the chat's mark
 * ([Screen.Chat.nonce]). They go with the next question as fresh_document_ids, so that the PC looks at them first. With
 * none the field is left out and the PC decides on its own, as for photos from the camera and documents shared from
 * other apps.
 */
internal class FreshUploads {
    private val byChat = mutableMapOf<Long, List<Int>>()

    /** the document arrived on the PC */
    @Synchronized
    fun add(chat: Long, documentId: Int) {
        byChat[chat] = (byChat[chat].orEmpty() - documentId + documentId).takeLast(MAX_FRESH_DOCUMENTS)
    }

    /** null when there are none: the field is then left out */
    @Synchronized
    fun of(chat: Long): List<Int>? = byChat[chat]?.takeIf { it.isNotEmpty() }

    /** the answer came: these went with it; documents that arrived meanwhile stay for the next question */
    @Synchronized
    fun answered(chat: Long, sent: List<Int>?) {
        if (sent == null) return
        val left = byChat[chat].orEmpty() - sent.toSet()
        if (left.isEmpty()) byChat.remove(chat) else byChat[chat] = left
    }

    /**
     * Asks with the documents of this chat. They are forgotten once the answer has come; a question that fails keeps
     * them for the next one.
     */
    suspend fun <T> sendWith(chat: Long, request: ChatRequest, ask: suspend (ChatRequest) -> T): T {
        val ids = of(chat)
        val result = ask(request.copy(freshDocumentIds = ids))
        answered(chat, ids)
        return result
    }
}
