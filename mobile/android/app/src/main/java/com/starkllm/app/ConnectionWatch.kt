package com.starkllm.app

import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import java.time.Duration
import java.time.ZonedDateTime
import kotlinx.coroutines.withTimeoutOrNull

// Whether the PC can still be reached, while the app is open and nobody touches it (#645)

/**
 * The first pause between two quiet checks, and the longest. A computer that goes away, comes back or removes this
 * phone shows in the top bar within about 15 s while the app is open (2.10 phone test: 40 s to minutes with 30 s to
 * 5 min); the checks run only while the app is in the foreground, one small hello each.
 */
internal const val RECHECK_FIRST_MS = 10_000L
internal const val RECHECK_MAX_MS = 15_000L

/** The next pause; after a change of the PC's state the checks begin again with the shortest */
internal fun nextPause(pause: Long, changed: Boolean): Long =
    if (changed) RECHECK_FIRST_MS else (pause * 2).coerceAtMost(RECHECK_MAX_MS)

/**
 * Nothing else is asking the PC just now. An answer, an upload or a read says by itself whether the PC is there (and a PC
 * busy with an answer must not look lost), and waiting questions have their own check every half minute (waitForPc).
 */
internal val UiState.mayRecheck: Boolean
    get() = link != null && !checking && !busy && answeringFor == null && queueSending == null && !uploading && !transcribing && !rewriting &&
        (hello != null || queue.none { !it.failed })

/**
 * Asks the PC again and again, quietly ([AppViewModel.recheck]), until it is cancelled. MainActivity runs it only while the
 * app is in the foreground: in the background nothing is asked.
 */
internal suspend fun AppViewModel.watchConnection() {
    var pause = RECHECK_FIRST_MS
    var seen = state.value.reach
    while (true) {
        // a request of the user may find out first
        val changed = withTimeoutOrNull(pause) { state.first { it.reach != seen && it.reach != Reach.CHECKING } }
        if (changed != null) {
            seen = changed.reach
            pause = RECHECK_FIRST_MS
            continue
        }
        recheck()
        val now = state.value.reach
        pause = nextPause(pause, now != seen)
        if (now != Reach.CHECKING) seen = now
    }
}

/** how long until the phone's next midnight (its own time zone, summer time included), and a second more */
internal fun untilNextDay(now: ZonedDateTime = com.starkllm.app.data.phoneNow()): Long =
    Duration.between(now, now.toLocalDate().plusDays(1).atStartOfDay(now.zone)).toMillis() + 1_000L

/**
 * Counts the deadlines again from their dates when the day changes, also when the app stays open over midnight (and
 * after every return to the foreground, as the phone's clock or time zone may have changed meanwhile).
 */
internal suspend fun AppViewModel.watchDay() {
    while (true) {
        dayChanged()
        delay(untilNextDay().coerceAtMost(3_600_000L))
    }
}
