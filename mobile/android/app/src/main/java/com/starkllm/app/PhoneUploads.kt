package com.starkllm.app

import com.starkllm.app.data.StarkApi
import com.starkllm.app.data.Workspace
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import okhttp3.RequestBody

/** Documents and photos on their way to the PC, the part of [AppViewModel] for it: one after the other, with Cancel */
internal class PhoneUploads(
    private val state: MutableStateFlow<UiState>,
    private val api: () -> StarkApi?,
    private val scope: CoroutineScope,
    private val failed: (StarkApi, Exception) -> Unit,
) {
    private val jobs = mutableSetOf<Job>()
    private val one = Mutex()

    /** onDone: after the upload, sent, cancelled or failed (a photo taken for it is deleted then) */
    fun send(ws: Workspace, fileName: String, body: RequestBody, onDone: () -> Unit) {
        val a = api() ?: return onDone()
        state.update { it.copy(uploading = true, notice = null, info = null) }
        lateinit var job: Job
        job = scope.launch(start = CoroutineStart.LAZY) {
            try {
                one.withLock {
                    state.update { it.copy(uploadPart = null) }
                    a.upload(ws.id, fileName, body) { part -> state.update { it.copy(uploadPart = part) } }
                }
                state.update { it.copy(info = Info(R.string.uploaded, ws.name)) }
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

    /** also the ones that wait for their turn */
    fun cancel() = jobs.toList().forEach { it.cancel() }
}
