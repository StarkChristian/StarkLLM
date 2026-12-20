package com.starkllm.app

import com.starkllm.app.data.ApiException
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.Home
import com.starkllm.app.data.onDay
import java.time.LocalDate
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.Problem
import com.starkllm.app.data.QuestionQueue
import com.starkllm.app.data.Session
import com.starkllm.app.ui.Words
import java.util.Locale

// What the app does while the PC cannot be reached (moved out of AppViewModel.kt, which is at its size budget)

/**
 * What the phone kept of the PC [pcId] (#668), shown until the PC answers: its workspaces (New chat opens a chat in the
 * one used last, and the question waits on the phone) and its open deadlines (with a note that they may be out of date).
 * What was read from the PC already stays.
 */
internal fun UiState.withKept(prefs: AppPrefs, pcId: String): UiState {
    val keptWorkspaces = if (workspaces == null) prefs.workspacesOf(pcId) else null
    val keptDeadlines = if (deadlines == null && prefs.deadlinesKept) prefs.cachedDeadlines else null
    return copy(
        workspaces = workspaces ?: keptWorkspaces, workspacesKept = workspacesKept || keptWorkspaces != null,
        deadlines = deadlines ?: keptDeadlines, deadlinesKept = deadlinesKept || keptDeadlines != null,
    )
}

/**
 * What a read of the home card, the inbox count and the deadlines brought. A deadline list that could not be read stays,
 * but it is marked as kept (it may be out of date); one that was read is counted for today on this phone (#668).
 */
internal fun UiState.withDashboard(home: Home?, count: Int?, read: List<Deadline>?): UiState = copy(
    home = home ?: this.home, inboxCount = count ?: inboxCount,
    deadlines = read?.let { onDay(it) } ?: deadlines, deadlinesKept = read == null && deadlines != null,
)

/** The same list on a new day (the app stayed open over midnight): days and states counted again from the dates */
internal fun UiState.onToday(today: LocalDate): UiState = copy(deadlines = deadlines?.map { it.onDay(today) })

/** why a question for a PC that cannot be reached was not kept */
internal fun notKept(added: QuestionQueue.Added, locale: Locale = Locale.getDefault()): Notice =
    if (added == QuestionQueue.Added.FULL) Notice(null, text = R.string.queue_full, arg = Words.number(QuestionQueue.MAX.toLong(), locale))
    else Notice(null, text = R.string.queue_not_kept)

/** the PC could not be reached at all (not: it refused, or another device answered at its address) */
internal fun keepsForLater(e: Exception): Boolean = (e as? ApiException)?.problem?.keepsForLater == true

internal fun staysWaiting(e: Exception): Boolean = (e as? ApiException)?.problem?.staysWaiting == true

/** the question (or upload) went to the PC before the connection broke: it must not be sent again */
internal fun wasSent(e: Exception): Boolean = (e as? ApiException)?.problem == Problem.SENT

/** how the newest answer of a chat ended, when it is not whole (a question without an answer: "error") */
internal fun statusOf(s: Session?): String? {
    val last = s?.messages?.lastOrNull() ?: return null
    return if (last.role != "assistant") "error" else last.status?.takeIf { it != "complete" }
}
