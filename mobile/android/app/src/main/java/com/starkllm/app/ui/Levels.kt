package com.starkllm.app.ui

import androidx.annotation.StringRes
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.starkllm.app.R
import com.starkllm.app.UiState
import com.starkllm.app.data.KnownLevel
import com.starkllm.app.data.NetworkLevel
import java.text.DateFormat
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.util.Date
import java.util.Locale

@StringRes
internal fun levelName(level: NetworkLevel): Int = when (level) {
    NetworkLevel.CONNECTED -> R.string.netlevel_connected
    NetworkLevel.HOME -> R.string.netlevel_home
    NetworkLevel.CONFIDENTIAL -> R.string.netlevel_confidential
}

@StringRes
private fun levelNote(level: NetworkLevel): Int = when (level) {
    NetworkLevel.CONNECTED -> R.string.netlevel_connected_note
    NetworkLevel.HOME -> R.string.netlevel_home_note
    NetworkLevel.CONFIDENTIAL -> R.string.netlevel_confidential_note
}

/** The only way a phone has: to Confidential ("go-offline"), and only when the PC offers it and it is stricter than now */
internal fun mayChoose(state: UiState, level: NetworkLevel): Boolean {
    val now = state.networkLevel ?: return false
    return level == NetworkLevel.CONFIDENTIAL && level > now && state.canManage && "go-offline" in state.pc?.actions.orEmpty()
}

/**
 * The connection level of the PC: the three of the switch on the PC, the one in force marked by a word, a tick and TalkBack's
 * "selected". A phone can only make it stricter; the others are not buttons.
 */
@Composable
internal fun LevelsCard(state: UiState, onConfidential: () -> Unit) {
    val now = state.networkLevel ?: return
    SectionLabel(stringResource(R.string.netlevel_title), start = 4.dp)
    Surface(shape = CardShape, color = MaterialTheme.colorScheme.surfaceContainer, modifier = Modifier.fillMaxWidth().testTag("levels")) {
        Column(Modifier.padding(vertical = 4.dp).selectableGroup()) {
            NetworkLevel.entries.forEach { level ->
                val mine = level == now
                val choose = mayChoose(state, level) && state.actionRunning == null
                Row(
                    Modifier.fillMaxWidth().testTag("level-${level.id}")
                        .selectable(selected = mine, enabled = mine || choose, role = Role.RadioButton, onClick = { if (choose) onConfidential() })
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(
                        when (level) { NetworkLevel.CONNECTED -> StarkIcons.Globe; NetworkLevel.HOME -> Icons.Filled.Home; NetworkLevel.CONFIDENTIAL -> Icons.Filled.Lock },
                        null, Modifier.size(20.dp), tint = if (mine) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                        Text(stringResource(levelName(level)), style = MaterialTheme.typography.bodyLarge, fontWeight = if (mine) FontWeight.SemiBold else null)
                        Text(stringResource(levelNote(level)), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (mine) Icon(Icons.Filled.Check, null, Modifier.size(20.dp), tint = MaterialTheme.colorScheme.primary)
                }
            }
        }
    }
    Text(
        listOfNotNull(
            if (now == NetworkLevel.HOME) stringResource(R.string.netlevel_home_here) else null,
            stringResource(R.string.netlevel_phone), stringResource(R.string.netlevel_scope),
        ).joinToString(" "),
        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(horizontal = 4.dp),
    )
}

/** While the PC is not reached: what it said last, with the time (and the day, when it was not today). Never more. */
@Composable
internal fun lastKnownText(state: UiState): String? {
    val known = state.knownLevel?.takeIf { state.hello == null && !state.silent } ?: return null
    val locale = LocalConfiguration.current.locales[0]
    return stringResource(R.string.netlevel_last, stringResource(levelName(known.level)), whenText(known, state, locale))
}

private fun whenText(known: KnownLevel, state: UiState, locale: Locale): String {
    val time = DateFormat.getTimeInstance(DateFormat.SHORT, locale).format(Date(known.at))
    val day = Instant.ofEpochMilli(known.at).atZone(ZoneId.systemDefault()).toLocalDate()
    return if (day == LocalDate.now()) time else Dates.show(day, locale, state.calendar) + Words.comma(locale) + time
}

/** behind "Connected": the level, when it is another one */
@Composable
internal fun levelSuffix(state: UiState): String =
    state.networkLevel?.takeIf { it != NetworkLevel.CONNECTED }?.let { " · " + stringResource(levelName(it)) }.orEmpty()
