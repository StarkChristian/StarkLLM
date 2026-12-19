package com.starkllm.app

import androidx.annotation.StringRes
import com.starkllm.app.data.Problem
import com.starkllm.app.data.Workspace

// Small types of the app's state (moved out of AppViewModel.kt, which is at its size budget)

/** the chats the drawer lists: the newest of all workspaces, filtered there by the chosen one (ui/ChatList.kt) */
const val RECENT_CHATS = 60

/**
 * A problem to show; notACode is the phone's own (the camera saw another QR code), text (with its one argument) one that
 * is no Problem. again: what "Try again" does (a read the PC was too busy for).
 */
data class Notice(
    val problem: Problem?, val notACode: Boolean = false, @StringRes val text: Int? = null, val arg: String = "",
    val again: (() -> Unit)? = null,
)

/** A waiting question the PC has answered meanwhile: the home screen offers to open its chat */
data class Answered(
    val id: String, val workspace: Workspace, val chatId: Int, val question: String,
    /** null: the answer is whole; else how it ended ("stopped", "error", "incomplete") or "generating" */
    val status: String? = null,
)

/**
 * What the app says after an action on the PC. The PC answers "go offline" before it does it (its link to the phone
 * closes with it), so the phone knows only that the PC accepted it, never that it is offline.
 */
@StringRes
internal fun actionText(name: String, ok: Boolean): Int = when (name) {
    "go-offline" -> if (ok) R.string.action_offline_started else R.string.action_offline_failed
    else -> if (ok) R.string.action_backup_done else R.string.action_backup_failed
}

/** A short confirmation (not an error): the text and its one argument */
data class Info(@StringRes val text: Int, val arg: String = "")
