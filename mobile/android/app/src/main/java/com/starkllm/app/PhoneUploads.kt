package com.starkllm.app

import com.starkllm.app.data.ApiException
import com.starkllm.app.data.Problem
import com.starkllm.app.data.StarkApi
import com.starkllm.app.data.Workspace
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import okhttp3.RequestBody
import java.io.File

/** the engine refuses more (documents.py, MAX_FILE_SIZE): said before half an hour of sending */
internal const val MAX_UPLOAD_BYTES = 100L * 1024 * 1024
/** how often, and for how long, the PC is asked whether it has read the document (as the iPhone app) */
private const val READ_ASK_MS = 2_000L
private const val READ_TRIES = 300
/** the look at a photo before it is sent: longer, and the photo goes out without it */
private const val PHOTO_LOOK_MS = 8_000L

/** Documents and photos on their way to the PC, the part of [AppViewModel] for it: one after the other, with Cancel */
internal class PhoneUploads(
    private val state: MutableStateFlow<UiState>,
    private val api: () -> StarkApi?,
    private val scope: CoroutineScope,
    /** for the PC in use: ended when another one is used */
    private val watch: (suspend CoroutineScope.() -> Unit) -> Job,
    private val onRead: suspend (StarkApi) -> Unit,
    private val failed: (StarkApi, Exception) -> Unit,
) {
    private val jobs = mutableSetOf<Job>()
    /** what went out from a chat's attach sheet: for its next question */
    val fresh = FreshUploads { names -> state.update { it.copy(attached = names) } }
    private val one = Mutex()

    /**
     * chat: the mark of the chat whose attach sheet sent it, for [fresh]. onDone: after the upload, sent, cancelled or
     * failed (a photo taken for it is deleted then)
     */
    fun send(ws: Workspace, fileName: String, body: RequestBody, chat: Long? = null, onDone: () -> Unit = {}) {
        val a = api() ?: return onDone()
        state.update { it.copy(uploading = true, notice = null, info = null) }
        lateinit var job: Job
        job = scope.launch(start = CoroutineStart.LAZY) {
            try {
                // the turn is taken first, before anything waits: the documents go in the order they were chosen
                val sent = one.withLock {
                    // -1: the app that shares it does not know the size; then the PC says it
                    val size = withContext(Dispatchers.IO) { runCatching { body.contentLength() }.getOrDefault(-1L) }
                    if (size > MAX_UPLOAD_BYTES) throw ApiException(Problem.TOO_LARGE, "$size bytes")
                    state.update { it.copy(uploadPart = null) }
                    a.upload(ws.id, fileName, body) { part -> state.update { it.copy(uploadPart = part) } }
                }
                chat?.let { fresh.add(it, sent.id, fileName) }
                state.update { it.copy(info = Info(R.string.uploaded, ws.name)) }
                // not one of the jobs: the next document can go out meanwhile, and Cancel is not about this one
                if (a === api()) watch { sayWhenRead(a, ws.id, sent.id, sent.readable) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                failed(a, e)
            } finally {
                jobs -= job
                state.update { it.copy(uploading = jobs.isNotEmpty(), uploadPart = null) }
                onDone()
            }
        }
        jobs += job
        job.start()
    }

    /**
     * A quick look of the PC at a photo before it is sent (backend services/photo_quality.py), with a small copy: its
     * problems, the weightiest first. None when the PC cannot tell (an older PC, no connection, too slow): the photo is
     * then simply sent, as before.
     */
    suspend fun problems(file: File): List<String> {
        val a = api() ?: return emptyList()
        return try {
            withTimeoutOrNull(PHOTO_LOOK_MS) {
                val copy = withContext(Dispatchers.Default) { PhotoCopy.of(file) } ?: return@withTimeoutOrNull emptyList()
                a.photoProblems(copy.jpeg, copy.width, copy.height)
            } ?: emptyList()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            emptyList()
        }
    }

    /** The PC reads the document after it arrived (text, OCR, search index): asked until it has, at most ten minutes */
    private suspend fun sayWhenRead(a: StarkApi, workspaceId: Int, documentId: Int, atOnce: Boolean?) {
        var readable = atOnce
        var tries = 0
        while (readable == null && tries++ < READ_TRIES) {
            delay(READ_ASK_MS)
            readable = try {
                a.documentStatus(workspaceId, documentId).readable
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                null                    // out of reach for a moment: asked again
            }
        }
        if (readable == null) return
        if (readable) {
            state.update { it.copy(info = Info(R.string.upload_ready)) }
            onRead(a)
        } else {
            // stays until it is closed: the document will not be found by any question
            state.update { it.copy(info = null, notice = Notice(null, text = R.string.upload_unreadable)) }
        }
    }

    /** also the ones that wait for their turn */
    fun cancel() = jobs.toList().forEach { it.cancel() }
}
