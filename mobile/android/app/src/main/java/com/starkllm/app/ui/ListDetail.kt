package com.starkllm.app.ui

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.fragment.app.FragmentActivity
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState

// List and detail side by side, on a tablet or an unfolded foldable: a workspace's chats on the start side (left; right
// in Arabic and Persian, a Row mirrors itself), the open chat beside them. A phone shows one at a time, as before.

/** Two panes: a device with a smallest width of 600 dp or more, whose window is at least that wide now (split screen) */
@Composable
internal fun isListDetail(): Boolean = LocalConfiguration.current.let { it.smallestScreenWidthDp >= 600 && it.screenWidthDp >= 600 }

/** The chat list that [screen] shows or was opened from; null for every other screen (a chat opened from home too) */
internal fun chatListOf(screen: Screen): Screen.Chats? = when (screen) {
    is Screen.Chats -> screen
    is Screen.Chat -> screen.from as? Screen.Chats
    else -> null
}

/** Set inside the two panes; [openChatId] is the chat shown beside the list */
private data class Panes(val openChatId: Int?)

private val LocalPanes = compositionLocalOf<Panes?> { null }

/** The chat's back arrow: none beside its list (the list is already there; the system's back still closes the chat) */
@Composable
internal fun backUnlessBesideList(back: () -> Unit): (() -> Unit)? = if (LocalPanes.current == null) back else null

/** The list's back arrow leaves the list: beside an open chat too, where one step back would only close the chat */
@Composable
internal fun chatListBack(vm: AppViewModel): () -> Unit {
    val beside = LocalPanes.current != null
    return { if (beside) vm.go(Screen.Workspaces) else vm.back() }
}

/** A chat's row in the list; the one open beside it has a frame, and TalkBack says it is selected */
@Composable
internal fun chatRowModifier(chatId: Int): Modifier {
    val row = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)
    return if (LocalPanes.current?.openChatId != chatId) row
    else row.border(2.dp, MaterialTheme.colorScheme.primary, CardShape).semantics { selected = true }
}

@Composable
internal fun ChatListDetail(state: UiState, vm: AppViewModel, list: Screen.Chats, chat: Screen.Chat?, activity: FragmentActivity) {
    // the open chat was deleted in the list: its pane closes (a new chat is not in the list until the PC has it)
    var wasListed by remember(chat?.nonce) { mutableStateOf(false) }
    val listed = chat?.chatId != null && state.chats?.any { it.id == chat.chatId } == true
    LaunchedEffect(listed, state.chats) {
        if (listed) wasListed = true else if (wasListed && state.chats != null) vm.back()
    }
    val wide = LocalConfiguration.current.screenWidthDp >= 840
    CompositionLocalProvider(LocalPanes provides Panes(chat?.chatId)) {
        Row(Modifier.fillMaxSize()) {
            Box(Modifier.width(if (wide) 360.dp else 300.dp).fillMaxHeight().testTag("list-pane")) {
                // a problem is said once: beside an open chat, the chat's pane says it
                ChatsScreen(if (chat == null) state else state.copy(notice = null), vm, list)
            }
            VerticalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Box(Modifier.weight(1f).fillMaxHeight().testTag("detail-pane")) {
                if (chat == null) NoChatChosen()
                // keyed by the chat: the question being typed and the scroll position belong to one chat
                else key(chat.nonce) { CappedWidth { ChatScreen(state, vm, chat, activity) } }
            }
        }
    }
}

@Composable
private fun NoChatChosen() {
    Column(Modifier.fillMaxSize().padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        Lucy(Modifier.width(140.dp), description = stringResource(R.string.lucy))
        Text(stringResource(R.string.empty_chat_hint), style = MaterialTheme.typography.bodyLarge, textAlign = TextAlign.Center,
            color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 16.dp))
    }
}
