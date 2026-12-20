package com.starkllm.app.ui

import androidx.annotation.StringRes
import com.starkllm.app.R
import com.starkllm.app.UiState

// What stands in a list the app has not read from the PC yet (tablet and phone tests of #673): never an empty page, and
// never "there are none", which the app cannot know before the PC has answered.

/** "Loading" while the PC is being asked, else [whenAnswered]: the list comes when the PC answers */
@StringRes
internal fun unreadText(state: UiState, @StringRes whenAnswered: Int): Int =
    if (state.checking || state.busy) R.string.loading else whenAnswered

/**
 * Under the chosen workspace in the drawer when it lists no chats: "no chats" only when they were read from the PC, and
 * not when it has some and only the search for [query] finds none.
 */
@StringRes
internal fun noChatsText(state: UiState, query: String = ""): Int {
    val chosen = state.workspace
    if (query.isNotBlank() && state.recent.any { it.workspace.id == chosen?.id }) return R.string.no_chat_found
    val known = if (chosen == null) state.workspaces != null else chosen.id in state.chatsRead
    return if (known) R.string.no_chats else unreadText(state, R.string.chats_unread)
}
