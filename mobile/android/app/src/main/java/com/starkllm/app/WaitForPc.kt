package com.starkllm.app

import com.starkllm.app.data.Hello
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.isActive

/** the pause between two checks while questions wait for the PC */
internal const val RETRY_MS = 30_000L

/**
 * While questions wait ([waiting]) and the app is in the foreground ([foreground]): the PC is asked every half minute
 * whether it can be reached again, with the small hello only, given up after [withinMs] like every other hello. In the
 * background nothing is asked (no battery use there); back in the foreground the checks go on.
 * [signedIn]: the PC can be reached already, so [send] sends the questions; [back]: a PC that answered and is signed in.
 */
internal suspend fun retryWhileWaiting(
    foreground: StateFlow<Boolean>,
    waiting: () -> Boolean,
    signedIn: () -> Boolean,
    send: suspend () -> Unit,
    hello: suspend (withinMs: Long) -> Hello?,
    back: suspend (Hello) -> Unit,
    pauseMs: Long = RETRY_MS,
    withinMs: Long = HELLO_WITHIN_MS,
) {
    while (currentCoroutineContext().isActive && waiting()) {
        delay(pauseMs)
        foreground.first { it }
        if (!waiting()) break
        if (signedIn()) {
            send()
            continue
        }
        // nobody is signed in on the PC yet, or it cannot be reached: asked again quietly, without its notice each time
        back(hello(withinMs)?.takeIf { it.signedIn } ?: continue)
    }
}
