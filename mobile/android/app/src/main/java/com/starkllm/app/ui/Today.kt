package com.starkllm.app.ui

import androidx.annotation.StringRes
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.UiState

// ---- Today (chat page F on the phone): the parts that are new with it

/** The greeting at [hour] o'clock on the phone's clock (phoneNow, the same clock as the deadlines' states; #668) */
@StringRes
internal fun greetingFor(hour: Int): Int = when (hour) {
    in 5..10 -> R.string.greeting_morning
    in 11..17 -> R.string.greeting_day
    else -> R.string.greeting_evening
}

/** Under deadlines the phone kept from an earlier start, while the PC cannot be reached (#668): they may be out of date */
@Composable
internal fun KeptNote(modifier: Modifier = Modifier) {
    Text(stringResource(R.string.deadlines_kept), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier.testTag("deadlines-kept"))
}

/**
 * The one clear way to start (owner, 14 Dec 2026): a big New chat button at the bottom of Today, at least 56 dp high, with
 * "Asks in [workspace]" under it to choose where the new chat goes. A tap opens an empty chat with the keyboard up.
 */
@Composable
internal fun NewChatBar(state: UiState, vm: AppViewModel) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
        Button(
            onClick = vm::startNewChat,
            shape = RoundedCornerShape(16.dp),
            contentPadding = PaddingValues(horizontal = 18.dp, vertical = 10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).testTag("new-chat"),
        ) {
            Icon(Icons.Filled.Edit, null, Modifier.size(20.dp))
            Column(Modifier.weight(1f).padding(start = 12.dp)) {
                Text(stringResource(R.string.new_chat), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(R.string.new_chat_hint), style = MaterialTheme.typography.bodySmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
        }
        if (!state.workspaces.isNullOrEmpty()) {
            Row(Modifier.padding(top = 6.dp, start = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(R.string.asks_in), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                WorkspaceChip(state, vm, Modifier.padding(start = 6.dp))
            }
        }
    }
}

/** The last two chats (of all workspaces): a tap opens one; the rest are in the drawer */
@Composable
internal fun RecentChatsCard(state: UiState, vm: AppViewModel) {
    val recent = state.recent.take(2)
    if (recent.isEmpty()) return
    Spacer(Modifier.height(10.dp))
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth().testTag("recent-chats")) {
        Column(Modifier.padding(vertical = 8.dp)) {
            Text(stringResource(R.string.recent_chats), style = MaterialTheme.typography.titleSmall,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp).semantics { heading() })
            recent.forEach { r ->
                Row(
                    Modifier.fillMaxWidth().clickable { vm.openChat(r.workspace, r.chat) }.heightIn(min = 48.dp).padding(horizontal = 14.dp, vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(StarkIcons.Chat, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.primary)
                    Column(Modifier.weight(1f).padding(start = 10.dp)) {
                        Text(bidi(r.chat.title).ifBlank { stringResource(R.string.new_chat) }, style = MaterialTheme.typography.bodyMedium.copy(textDirection = TextDirection.Content),
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(bidi(r.workspace.name), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
                    }
                }
            }
        }
    }
}
