package com.starkllm.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.fragment.app.FragmentActivity
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.UiState
import com.starkllm.app.data.documentSummary
import com.starkllm.app.data.letterWarning

// ---- documents (design B: one of the four places of the pill)

/** The new documents the PC read, the photo button, and the workspaces (each opens its chats) */
@Composable
internal fun DocumentsScreen(state: UiState, vm: AppViewModel, openDrawer: () -> Unit) {
    val locale = LocalConfiguration.current.locales[0]
    StarkScaffold(topBar = {
        Bar(stringResource(R.string.nav_documents), subtitle = pcSubtitle(state), onMenu = openDrawer) {
            IconButton(onClick = vm::refreshAll) { Icon(Icons.Filled.Refresh, stringResource(R.string.refresh)) }
        }
    }) { pad ->
        val recent = state.home?.recent.orEmpty()
        val deadlines = state.deadlines.orEmpty()
        LazyColumn(Modifier.padding(pad).fillMaxSize(), contentPadding = PaddingValues(bottom = 24.dp)) {
            item {
                if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth()) else Spacer(Modifier.height(4.dp))
                NoticeCard(state, vm)
                Box(Modifier.padding(horizontal = 16.dp, vertical = 6.dp)) { PhotoLetterButton(state) }
                SectionLabel(stringResource(R.string.recent_documents))
                if (recent.isEmpty()) EmptyHint(stringResource(if (state.home != null) R.string.documents_none else unreadText(state, R.string.documents_unread)))
            }
            items(recent, key = { "doc-${it.id}-${it.filename}" }) { doc ->
                GlassCard(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp)) {
                    Row(Modifier.padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(38.dp).clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.primaryContainer),
                            contentAlignment = Alignment.Center) {
                            Icon(StarkIcons.Document, null, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onPrimaryContainer)
                        }
                        Column(Modifier.weight(1f).padding(start = 12.dp)) {
                            letterWarning(doc)?.let { LetterWarningTag(it) }
                            Text(documentSummary(doc, letterKindText(doc.letterKind), deadlines, locale), style = MaterialTheme.typography.bodyMedium,
                                maxLines = 3, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 2.dp).testTag("document-row"))
                            doc.workspace?.takeIf { it.isNotBlank() }?.let {
                                Text(bidi(it), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1,
                                    overflow = TextOverflow.Ellipsis)
                            }
                        }
                    }
                }
            }
            item { SectionLabel(stringResource(R.string.workspaces)) }
            val workspaces = state.workspaces.orEmpty()
            if (workspaces.isEmpty()) item { EmptyHint(stringResource(if (state.workspaces != null) R.string.no_workspaces else unreadText(state, R.string.workspaces_unread))) }
            items(workspaces, key = { "ws-${it.id}" }) { ws ->
                ListCard(StarkIcons.Folder, workspaceName(ws.name), onClick = { vm.openWorkspace(ws) }) {
                    Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

// ---- privacy (design B: the switch of the PC's privacy, as a track of three)

internal enum class Mode { CONNECTED, OFFLINE, CONFIDENTIAL }

/**
 * The stops of the track: Connected and Offline always; "Confidential" only while the PC is in it (owner, 8 Dec), never
 * as a label in Connected or Offline
 */
internal fun shownModes(now: Mode?): List<Mode> =
    if (now == Mode.CONFIDENTIAL) Mode.entries else listOf(Mode.CONNECTED, Mode.OFFLINE)

/**
 * How private StarkLLM on the PC is: connected (the phone talks to it), fully offline, confidential (set on the PC only).
 * The phone can only make it more private: "Switch fully offline" (with the fingerprint, at the "manage" level); the way
 * back is on the PC.
 */
@Composable
internal fun PrivacyScreen(state: UiState, vm: AppViewModel, activity: FragmentActivity, openDrawer: () -> Unit) {
    var confirmOffline by remember { mutableStateOf(false) }
    val confirmTitle = stringResource(R.string.confirm_action)
    val now = if (state.hello != null && !state.silent) Mode.CONNECTED else null
    StarkScaffold(topBar = { Bar(stringResource(R.string.nav_privacy), subtitle = pcSubtitle(state), onMenu = openDrawer) }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
            NoticeCard(state, vm, Modifier)
            Text(stringResource(R.string.privacy_intro), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 4.dp))
            GlassCard(Modifier.fillMaxWidth().testTag("privacy-track")) {
                Column(Modifier.padding(vertical = 8.dp)) {
                    val modes = shownModes(now)
                    modes.forEachIndexed { i, mode ->
                        val (title, hint) = when (mode) {
                            Mode.CONNECTED -> R.string.connected to R.string.mode_connected_hint
                            Mode.OFFLINE -> R.string.mode_offline to R.string.mode_offline_hint
                            Mode.CONFIDENTIAL -> R.string.mode_confidential to R.string.mode_confidential_hint
                        }
                        ModeRow(mode, stringResource(title), stringResource(hint), now, first = i == 0, last = i == modes.lastIndex)
                    }
                }
            }
            Row(Modifier.fillMaxWidth().clip(GlassShape).border(BorderStroke(1.dp, brand().copy(alpha = 0.4f)), GlassShape)
                .background(brand().copy(alpha = NOTE_TINT)).padding(12.dp), verticalAlignment = Alignment.Top) {
                Icon(StarkIcons.Shield, null, Modifier.size(18.dp), tint = brandText())
                Text(stringResource(R.string.privacy_switch_note), style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 10.dp))
            }
            if (state.canManage) {
                OutlinedButton(
                    onClick = { confirmOffline = true },
                    enabled = state.actionRunning == null && now == Mode.CONNECTED,
                    shape = RoundedCornerShape(16.dp),
                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                ) {
                    Icon(StarkIcons.CloudOff, null, Modifier.size(18.dp))
                    Text(stringResource(R.string.action_offline), Modifier.padding(start = 8.dp), style = MaterialTheme.typography.labelLarge)
                }
            } else if (state.hello != null) {   // before the PC answered it is not known what this phone may do
                Text(stringResource(R.string.actions_not_allowed), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 4.dp))
            }
            Text(stringResource(R.string.privacy_note), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 4.dp, vertical = 8.dp))
        }
    }
    if (confirmOffline) {
        AlertDialog(
            onDismissRequest = { confirmOffline = false },
            title = { Text(stringResource(R.string.action_offline), style = MaterialTheme.typography.titleLarge) },
            text = { Text(stringResource(R.string.action_offline_confirm), style = MaterialTheme.typography.bodyMedium) },
            confirmButton = {
                TextButton(onClick = {
                    confirmOffline = false
                    confirmPerson(activity, confirmTitle, activity.getString(R.string.action_offline)) { vm.runAction("go-offline") }
                }) { Text(stringResource(R.string.action_offline_go), color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = { TextButton(onClick = { confirmOffline = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

/** One stop of the track: a knob on the vertical line, lit (the brand colour, glowing) for the mode the PC is in now */
@Composable
private fun ModeRow(mode: Mode, title: String, hint: String, now: Mode?, first: Boolean = false, last: Boolean = false) {
    val on = mode == now
    val nowText = stringResource(R.string.mode_now)
    val line = MaterialTheme.colorScheme.outlineVariant
    Row(Modifier.fillMaxWidth().semantics { if (on) stateDescription = nowText }.padding(horizontal = 14.dp), verticalAlignment = Alignment.Top) {
        Box(Modifier.width(30.dp).height(72.dp), contentAlignment = Alignment.TopCenter) {
            Canvas(Modifier.fillMaxSize()) {
                val x = size.width / 2
                val w = 2.dp.toPx()
                if (!first) drawLine(line, androidx.compose.ui.geometry.Offset(x, 0f), androidx.compose.ui.geometry.Offset(x, 14.dp.toPx()), w)
                if (!last) drawLine(line, androidx.compose.ui.geometry.Offset(x, 30.dp.toPx()), androidx.compose.ui.geometry.Offset(x, size.height), w)
            }
            val knob = Modifier.padding(top = 12.dp).size(20.dp)
            if (on) Box(knob.brandGlow(10.dp, CircleShape, 0.7f).clip(CircleShape).background(Brush.linearGradient(listOf(LocalStarkTheme.current.bright, brand()))))
            else Box(knob.clip(CircleShape).border(2.dp, line, CircleShape))
        }
        Column(Modifier.weight(1f).padding(start = 8.dp, top = 10.dp, bottom = 8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(title, style = MaterialTheme.typography.titleSmall.copy(fontWeight = if (on) FontWeight.Black else FontWeight.SemiBold))
                if (on) Kicker(nowText, Modifier.padding(start = 8.dp))
            }
            Text(hint, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}
