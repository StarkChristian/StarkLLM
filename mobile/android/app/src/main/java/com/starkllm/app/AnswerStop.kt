package com.starkllm.app

import com.starkllm.app.data.StarkApi
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/** how long the PC has to end the answer itself before the app closes the connection */
internal const val STOP_WAIT_MS = 3_000L

/** The question being answered: what Stop needs of it */
internal class Asked(private val api: StarkApi, private val requestId: String) {
    /** the PC answered at all: a failure after this is a cut-off answer, not a question to keep for later */
    @Volatile var reached = false
    private var stopping = false

    /**
     * Stop: the PC is told first, so that it saves the answer as stopped. It ends the stream, and the app reads the
     * saved answer as after any other one. When nothing of the answer is here yet, when the PC refuses (up to 2.8.3) or
     * is silent, the app closes the connection, as ever; the PC takes the stop before or after that.
     */
    fun stop(scope: CoroutineScope, answer: Job) {
        if (stopping) return answer.cancel()        // pressed again: at once
        stopping = true
        var heard = false
        // not tied to the answer: it still goes out when the answer is closed
        val told = scope.launch { heard = runCatching { api.stopAnswer(requestId) }.isSuccess }
        if (!reached) return answer.cancel()
        scope.launch {
            withTimeoutOrNull(STOP_WAIT_MS) {
                told.join()
                if (heard) answer.join()
            }
            answer.cancel()
        }
    }
}
