package com.starkllm.app.ui

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.NavigationDrawerItem
import androidx.compose.material3.NavigationDrawerItemDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.PermanentDrawerSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.RecentChat
import java.time.LocalDate
import java.time.ZoneId

/**
 * The drawer, the one way between the places (chat page F on the phone, owner 14 Dec 2026; the floating pill is gone):
 * the PC and its state, the big New chat button, search and the workspace, the chats of that workspace by day (a long
 * press deletes one after asking), then the places. It slides in from the start side, from the right in Arabic and Persian.
 */
@OptIn(ExperimentalFoundationApi::class)
@Composable
internal fun Drawer(state: UiState, vm: AppViewModel, open: Boolean = true, close: () -> Unit) {
    var pcs by remember { mutableStateOf(false) }
    var query by rememberSaveable { mutableStateOf("") }
    // closed: the next time it shows all chats again, not the search of the last time (tablet test, 22 Dec 2026)
    LaunchedEffect(open) { if (!open) query = "" }
    var toDelete by remember { mutableStateOf<RecentChat?>(null) }
    val groups = remember(state.recent, state.workspace?.id, query) {
        chatGroups(state.recent, state.workspace?.id, query, LocalDate.now(), ZoneId.systemDefault())
    }
    val openChatId = (state.screen as? Screen.Chat)?.chatId
    DrawerSheet {
        LazyColumn {
            item {
                Row(Modifier.padding(start = 20.dp, top = 20.dp, bottom = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    GlowingMark(30.dp)
                    Text("StarkLLM", style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Black), modifier = Modifier.padding(start = 6.dp))
                }
                Surface(
                    onClick = { pcs = !pcs },
                    shape = CardShape,
                    color = glassFill(), border = glassBorder(),
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp),
                ) {
                    Row(Modifier.padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(StarkIcons.Computer, null, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.primary)
                        Column(Modifier.weight(1f).padding(start = 10.dp)) {
                            Text(bidi(state.link?.pcName.orEmpty()), style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            StatusLine(state)
                        }
                        Icon(if (pcs) StarkIcons.ExpandLess else StarkIcons.ExpandMore, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                if (pcs) {
                    state.links.forEach { l ->
                        NavigationDrawerItem(
                            label = { Text(bidi(l.pcName), style = MaterialTheme.typography.bodyMedium) },
                            icon = { if (l.id == state.link?.id) Icon(Icons.Filled.Check, null, Modifier.size(18.dp)) else Spacer(Modifier.size(18.dp)) },
                            selected = false,
                            onClick = { pcs = false; close(); vm.switchPc(l.id) },
                            modifier = Modifier.padding(horizontal = 12.dp),
                        )
                    }
                    NavigationDrawerItem(
                        label = { Text(stringResource(R.string.add_pc), style = MaterialTheme.typography.bodyMedium) },
                        icon = { Icon(Icons.Filled.Add, null, Modifier.size(18.dp)) },
                        selected = false,
                        onClick = { pcs = false; close(); vm.addPc() },
                        modifier = Modifier.padding(horizontal = 12.dp),
                    )
                }
                // the big New chat button first (owner 14 Dec: it must be easy to find)
                Button(
                    onClick = { close(); vm.startNewChat() },
                    shape = RoundedCornerShape(14.dp),
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 10.dp).heightIn(min = 52.dp).testTag("drawer-new-chat"),
                ) {
                    Icon(Icons.Filled.Edit, null, Modifier.size(18.dp))
                    Text(stringResource(R.string.new_chat), style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(start = 8.dp))
                }
                OutlinedTextField(
                    value = query,
                    onValueChange = { query = it },
                    placeholder = { Text(stringResource(R.string.search_chats), style = MaterialTheme.typography.bodyMedium, maxLines = 1) },
                    leadingIcon = { Icon(Icons.Filled.Search, null, Modifier.size(18.dp)) },
                    singleLine = true,
                    textStyle = MaterialTheme.typography.bodyMedium.copy(textDirection = TextDirection.Content),
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp).testTag("drawer-search"),
                )
                Row(Modifier.padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    WorkspaceChip(state, vm, Modifier, onManage = { close(); vm.go(Screen.Workspaces) })
                }
            }
            if (groups.isEmpty()) {
                item { EmptyHint(stringResource(noChatsText(state, query))) }
            }
            groups.forEach { (day, chats) ->
                item(key = "day-$day") { SectionLabel(stringResource(dayName(day))) }
                items(chats, key = { "${it.workspace.id}-${it.chat.id}" }) { r ->
                    val selected = r.chat.id == openChatId
                    val deleteLabel = stringResource(R.string.delete_chat)
                    Row(
                        Modifier.fillMaxWidth().padding(horizontal = 12.dp).heightIn(min = 48.dp).clip(RoundedCornerShape(12.dp))
                            .background(if (selected) MaterialTheme.colorScheme.secondaryContainer else Color.Transparent)
                            .combinedClickable(
                                onClick = { close(); vm.openChat(r.workspace, r.chat) },
                                onLongClick = if (state.canSend) ({ toDelete = r }) else null,
                                onLongClickLabel = if (state.canSend) deleteLabel else null,
                            )
                            .padding(horizontal = 14.dp, vertical = 10.dp)
                            .testTag("drawer-chat"),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        Icon(if (r.chat.pinned) Icons.Filled.Star else StarkIcons.Chat, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(chatTitle(r.chat.title), maxLines = 2, overflow = TextOverflow.Ellipsis,
                            style = MaterialTheme.typography.bodyMedium.copy(textDirection = TextDirection.Content,
                                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal))
                    }
                }
            }
            item {
                HorizontalDivider(Modifier.padding(horizontal = 20.dp, vertical = 10.dp))
                DrawerItem(Icons.Filled.Home, stringResource(R.string.home_title), state.screen == Screen.Home) { close(); vm.go(Screen.Home) }
                DrawerItem(StarkIcons.Document, stringResource(R.string.nav_documents), state.screen == Screen.Documents) { close(); vm.go(Screen.Documents) }
                DrawerItem(Icons.Filled.DateRange, stringResource(R.string.nav_deadlines), state.screen == Screen.Deadlines) { close(); vm.go(Screen.Deadlines) }
                DrawerItem(StarkIcons.Computer, stringResource(R.string.nav_this_pc), state.screen == Screen.ThisPc) { close(); vm.go(Screen.ThisPc) }
                DrawerItem(StarkIcons.Shield, stringResource(R.string.nav_privacy), state.screen == Screen.Privacy) { close(); vm.go(Screen.Privacy) }
                DrawerItem(Icons.Filled.Settings, stringResource(R.string.nav_settings), state.screen == Screen.Settings) { close(); vm.go(Screen.Settings) }
                DrawerItem(StarkIcons.Help, stringResource(R.string.nav_guide), state.screen == Screen.Guide) { close(); vm.go(Screen.Guide) }
                Spacer(Modifier.height(24.dp))
            }
        }
    }
    toDelete?.let { r ->
        AlertDialog(
            onDismissRequest = { toDelete = null },
            title = { Text(stringResource(R.string.delete_chat), style = MaterialTheme.typography.titleLarge) },
            text = { Text(stringResource(R.string.delete_chat_confirm, chatTitle(r.chat.title)), style = MaterialTheme.typography.bodyMedium) },
            confirmButton = {
                TextButton(onClick = { vm.deleteChat(r.workspace, r.chat); toDelete = null }) {
                    Text(stringResource(R.string.delete), color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = { TextButton(onClick = { toDelete = null }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

/** The sheet of the drawer; in a wide window the list that is always there beside the page (TwoPane.kt) */
@Composable
private fun DrawerSheet(content: @Composable ColumnScope.() -> Unit) {
    val colour = MaterialTheme.colorScheme.surfaceContainer
    if (LocalTwoPane.current) PermanentDrawerSheet(drawerContainerColor = colour, modifier = Modifier.fillMaxSize().testTag("drawer"), content = content)
    else ModalDrawerSheet(drawerContainerColor = colour, modifier = Modifier.padding(end = 56.dp).testTag("drawer"), content = content)
}

private fun dayName(d: ChatDay): Int = when (d) {
    ChatDay.PINNED -> R.string.chats_pinned
    ChatDay.TODAY -> R.string.chats_today
    ChatDay.YESTERDAY -> R.string.chats_yesterday
    ChatDay.EARLIER -> R.string.chats_earlier
}

@Composable
private fun DrawerItem(icon: ImageVector, label: String, selected: Boolean, onClick: () -> Unit) {
    NavigationDrawerItem(
        label = { Text(label, style = MaterialTheme.typography.bodyLarge) },
        icon = { Icon(icon, null, Modifier.size(20.dp)) },
        selected = selected,
        onClick = onClick,
        colors = NavigationDrawerItemDefaults.colors(unselectedContainerColor = Color.Transparent),
        modifier = Modifier.padding(horizontal = 12.dp),
    )
}
