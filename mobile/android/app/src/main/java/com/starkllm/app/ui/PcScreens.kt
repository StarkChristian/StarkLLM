package com.starkllm.app.ui

import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.platform.testTag
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.ui.semantics.Role
import androidx.compose.foundation.border
import androidx.compose.foundation.isSystemInDarkTheme
import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.text.format.DateUtils
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.biometric.BiometricManager
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton

import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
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
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import com.starkllm.app.AppViewModel
import com.starkllm.app.BuildConfig
import com.starkllm.app.R
import com.starkllm.app.Reach
import com.starkllm.app.UiState
import com.starkllm.app.online
import com.starkllm.app.reach
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.RadioButton
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.data.Deadline

// ---- deadlines

@Composable
internal fun DeadlinesScreen(state: UiState, vm: AppViewModel, openDrawer: () -> Unit) {
    val all = state.deadlines.orEmpty()
    val groups = listOf(
        R.string.state_overdue to all.filter { !it.done && it.state == "overdue" },
        R.string.state_today to all.filter { !it.done && it.state == "today" },
        R.string.state_soon to all.filter { !it.done && it.state == "soon" },
        R.string.state_upcoming to all.filter { !it.done && it.state == "upcoming" },
        R.string.state_done to all.filter { it.done },
    ).filter { it.second.isNotEmpty() }
    StarkScaffold(topBar = {
        Bar(stringResource(R.string.nav_deadlines), pc = state, onMenu = openDrawer) {
            IconButton(onClick = { vm.go(com.starkllm.app.Screen.Deadlines) }) { Icon(Icons.Filled.Refresh, stringResource(R.string.refresh)) }
        }
    }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize()) {
            if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth()) else Spacer(Modifier.height(4.dp))
            NoticeCard(state, vm)
            if (state.deadlinesKept) KeptNote(Modifier.padding(horizontal = 20.dp, vertical = 4.dp))
            if (groups.isEmpty()) EmptyHint(stringResource(if (state.deadlines != null) R.string.no_deadlines else unreadText(state, R.string.deadlines_unread)))
            LazyColumn(contentPadding = PaddingValues(bottom = 24.dp)) {
                groups.forEach { (label, list) ->
                    item(key = "h$label") { SectionLabel(stringResource(label)) }
                    items(list, key = { it.key }) { d -> DeadlineCard(d, state.calendar, state.canSend) { vm.setDone(d, !d.done) } }
                }
                item { Text(stringResource(R.string.deadlines_hint), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(20.dp)) }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun DeadlineCard(d: Deadline, calendar: CalendarChoice, canChange: Boolean, onToggle: () -> Unit) {
    val context = LocalContext.current
    val date = LocalConfiguration.current.locales[0].let { locale -> remember(d.date, locale, calendar) { Dates.deadline(d.date, locale, calendar) } }
    val color = stateColor(d)
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp)) {
        Row(Modifier.padding(start = 14.dp, end = 14.dp, top = 14.dp, bottom = 6.dp), verticalAlignment = Alignment.Top) {
            Box(Modifier.padding(top = 6.dp).size(8.dp).clip(CircleShape).background(color))
            Column(Modifier.weight(1f).padding(start = 12.dp)) {
                // the date and how urgent it is; wraps under each other at large text instead of being cut
                FlowRow(verticalArrangement = Arrangement.Center) {
                    Text(date, style = MaterialTheme.typography.titleSmall)
                    val rel = relativeText(d)
                    if (rel.isNotEmpty()) Text("${Words.separator(LocalConfiguration.current.locales[0])}$rel", style = MaterialTheme.typography.bodySmall.copy(fontWeight = FontWeight.SemiBold), color = color,
                        modifier = Modifier.align(Alignment.CenterVertically))
                }
                // sender, amount and the quote come from the letter: each line in its own direction (a German letter left to
                // right in the Arabic or Persian interface too), so the full stop stays at the end and the "·" between them
                val what = Words.letterLine(listOfNotNull(d.sender ?: d.title, d.amount?.let { Words.amount(it, LocalConfiguration.current.locales[0]) }))
                if (what.isNotEmpty()) Text(what, style = MaterialTheme.typography.bodyMedium.copy(textDirection = TextDirection.Content),
                    modifier = Modifier.fillMaxWidth().padding(top = 2.dp).testTag("deadline-what"))
                // the whole sentence (the PC sends at most 200 characters): the date and the amount are often at its end
                Text(d.text, style = MaterialTheme.typography.bodySmall.copy(textDirection = TextDirection.Content), color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.fillMaxWidth().padding(top = 4.dp).testTag("deadline-quote"))
                d.filename?.let {
                    Row(Modifier.padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(StarkIcons.Document, null, Modifier.size(12.dp), tint = MaterialTheme.colorScheme.primary)
                        Text(bidi(it), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1,
                            overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(start = 4.dp))
                    }
                }
                // the actions under the text: beside it they took the text's width at large font sizes
                FlowRow(Modifier.padding(top = 2.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    if (!d.done) {
                        TextButton(onClick = { CalendarInsert.open(context, d) }, contentPadding = PaddingValues(horizontal = 8.dp),
                            modifier = Modifier.testTag("add-to-calendar")) {
                            Icon(StarkIcons.Event, null, Modifier.size(16.dp))
                            Text(stringResource(R.string.add_to_calendar), Modifier.padding(start = 6.dp), style = MaterialTheme.typography.labelMedium)
                        }
                    }
                    if (canChange) {
                        TextButton(onClick = onToggle, contentPadding = PaddingValues(horizontal = 8.dp)) {
                            Icon(if (d.done) Icons.Filled.Refresh else Icons.Filled.Check, null, Modifier.size(16.dp))
                            Text(stringResource(if (d.done) R.string.reopen else R.string.mark_done), Modifier.padding(start = 6.dp), style = MaterialTheme.typography.labelMedium)
                        }
                    }
                }
            }
        }
    }
}

// ---- this PC

@Composable
internal fun ThisPcScreen(state: UiState, vm: AppViewModel, activity: FragmentActivity, openDrawer: () -> Unit) {
    var confirmOffline by remember { mutableStateOf(false) }
    var confirmUnpair by remember { mutableStateOf(false) }
    val link = state.link
    val pc = state.pc
    val confirmTitle = stringResource(R.string.confirm_action)
    StarkScaffold(topBar = {
        Bar(stringResource(R.string.nav_this_pc), onMenu = openDrawer) {
            IconButton(onClick = vm::refreshPc) { Icon(Icons.Filled.Refresh, stringResource(R.string.refresh)) }
        }
    }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
            NoticeCard(state, vm, Modifier)
            if (link != null) {
                Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth()) {
                    Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                        LucyRing(60.dp, live = state.online, description = stringResource(R.string.lucy))
                        Column(Modifier.padding(start = 14.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                            Text(bidi(link.pcName), style = MaterialTheme.typography.titleMedium)
                            StatusLine(state)
                            val version = pc?.version?.takeIf { it.isNotBlank() } ?: state.hello?.version
                            if (!version.isNullOrBlank()) Text(stringResource(R.string.pc_version, version), style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
            // a PC that cannot be reached is not "Loading": what it did not tell (model, what this phone may do) is left out
            val model = state.engine?.textModel?.let { m -> listOfNotNull(m.name, statusWord(m.status)).joinToString(" · ") }
            if (model != null || state.reach !in setOf(Reach.UNREACHABLE, Reach.ENGINE_DOWN, Reach.TOO_MANY_TRIES)) InfoRow(StarkIcons.Chip, stringResource(R.string.ai_model), model ?: stringResource(R.string.loading))
            val locale = LocalConfiguration.current.locales[0]
            pc?.backup?.let { b ->
                val text = if (!b.enabled) stringResource(R.string.backup_off) else listOfNotNull(
                    b.lastSuccess?.let { stringResource(R.string.backup_last, relative(it, locale, state.calendar)) },
                    b.nextDue?.let { stringResource(R.string.backup_next, relative(it, locale, state.calendar)) },
                    b.lastError?.let { stringResource(R.string.backup_error) },
                ).joinToString(" · ").ifEmpty { stringResource(R.string.backup_on) }
                InfoRow(StarkIcons.Backup, stringResource(R.string.backup), text)
            }
            pc?.protection?.let { p ->
                InfoRow(StarkIcons.Shield, stringResource(R.string.protection), stringResource(if (p.enabled) R.string.protection_on else R.string.protection_off))
            }
            if (state.hello != null) InfoRow(Icons.Filled.Lock, stringResource(R.string.this_phone_may), stringResource(levelText(state.level)))
            ListCard(StarkIcons.Shield, stringResource(R.string.nav_privacy), stringResource(R.string.privacy_open_hint), onClick = { vm.go(com.starkllm.app.Screen.Privacy) },
                modifier = Modifier) {
                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
            }

            if (state.hello != null) SectionLabel(stringResource(R.string.actions), start = 4.dp)
            if (state.canManage) {
                Button(
                    onClick = { confirmPerson(activity, confirmTitle, activity.getString(R.string.action_backup)) { vm.runAction("backup-now") } },
                    enabled = state.actionRunning == null,
                    shape = RoundedCornerShape(14.dp),
                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                ) {
                    if (state.actionRunning == "backup-now") CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                    else Icon(StarkIcons.Backup, null, Modifier.size(18.dp))
                    Text(stringResource(R.string.action_backup), Modifier.padding(start = 8.dp), style = MaterialTheme.typography.labelLarge)
                }
                OutlinedButton(
                    onClick = { confirmOffline = true },
                    enabled = state.actionRunning == null,
                    shape = RoundedCornerShape(14.dp),
                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                ) {
                    Icon(StarkIcons.CloudOff, null, Modifier.size(18.dp))
                    Text(stringResource(R.string.action_offline), Modifier.padding(start = 8.dp), style = MaterialTheme.typography.labelLarge)
                }
            } else if (state.hello != null) {
                Text(stringResource(R.string.actions_not_allowed), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 4.dp))
            }

            SectionLabel(stringResource(R.string.paired_pcs), start = 4.dp)
            state.links.forEach { l ->
                ListCard(StarkIcons.Computer, bidi(l.pcName), subtitle = l.addresses.firstOrNull(), onClick = { vm.switchPc(l.id) }, modifier = Modifier) {
                    if (l.id == link?.id) Icon(Icons.Filled.Check, null, tint = MaterialTheme.colorScheme.primary)
                }
            }
            OutlinedButton(onClick = vm::addPc, shape = RoundedCornerShape(14.dp), modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                Icon(Icons.Filled.Add, null, Modifier.size(18.dp))
                Text(stringResource(R.string.add_pc), Modifier.padding(start = 8.dp))
            }
            TextButton(onClick = { confirmUnpair = true }, modifier = Modifier.fillMaxWidth()) {
                Text(stringResource(R.string.unpair), color = MaterialTheme.colorScheme.error)
            }
            Spacer(Modifier.height(16.dp))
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
    if (confirmUnpair && link != null) {
        AlertDialog(
            onDismissRequest = { confirmUnpair = false },
            title = { Text(stringResource(R.string.unpair), style = MaterialTheme.typography.titleLarge) },
            text = { Text(stringResource(R.string.unpair_confirm), style = MaterialTheme.typography.bodyMedium) },
            confirmButton = { TextButton(onClick = { confirmUnpair = false; vm.removePc(link.id) }) { Text(stringResource(R.string.unpair), color = MaterialTheme.colorScheme.error) } },
            dismissButton = { TextButton(onClick = { confirmUnpair = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

private fun levelText(level: String) = when (level) {
    "ask" -> R.string.level_ask
    "manage" -> R.string.level_manage
    else -> R.string.level_work
}

@Composable
private fun statusWord(status: String) = when (status) {
    "online" -> stringResource(R.string.status_ready)
    "unknown" -> null
    else -> stringResource(R.string.status_not_ready)
}

/** "3 days ago"; from a week on the system would write a date of its own, so the app's dates take over */
private fun relative(millis: Long, locale: java.util.Locale, calendar: CalendarChoice): String =
    if (kotlin.math.abs(System.currentTimeMillis() - millis) >= DateUtils.WEEK_IN_MILLIS)
        Dates.show(java.time.Instant.ofEpochMilli(millis).atZone(java.time.ZoneId.systemDefault()).toLocalDate(), locale, calendar)
    else Words.digits(DateUtils.getRelativeTimeSpanString(millis, System.currentTimeMillis(), DateUtils.MINUTE_IN_MILLIS).toString(), locale)
        .replaceFirstChar { it.lowercase() }   // inside a sentence ("zuletzt vor 3 Tagen", not "Vor")

@Composable
private fun InfoRow(icon: ImageVector, title: String, value: String) {
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth()) {
        Row(Modifier.padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(icon, null, Modifier.size(20.dp), tint = MaterialTheme.colorScheme.primary)
            Column(Modifier.padding(start = 12.dp)) {
                Text(title, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(value, style = MaterialTheme.typography.bodyLarge)
            }
        }
    }
}

// ---- settings of the phone

@Composable
internal fun SettingsScreen(state: UiState, vm: AppViewModel, activity: FragmentActivity, openDrawer: () -> Unit, onBack: (() -> Unit)? = null) {
    val context = LocalContext.current
    val canLock = remember {
        BiometricManager.from(context).canAuthenticate(
            if (Build.VERSION.SDK_INT >= 30) BiometricManager.Authenticators.BIOMETRIC_STRONG or BiometricManager.Authenticators.DEVICE_CREDENTIAL
            else BiometricManager.Authenticators.BIOMETRIC_WEAK or BiometricManager.Authenticators.DEVICE_CREDENTIAL
        ) == BiometricManager.BIOMETRIC_SUCCESS
    }
    var notifyDenied by remember { mutableStateOf(false) }
    val notifyPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) vm.setReminders(true) else {
            notifyDenied = true
        }
    }
    if (notifyDenied) PermissionDialog(stringResource(R.string.permission_notifications)) { notifyDenied = false }
    val lockTitle = stringResource(R.string.app_lock)
    StarkScaffold(topBar = { Bar(stringResource(R.string.nav_settings), onBack = onBack, onMenu = openDrawer.takeIf { onBack == null }) }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            SectionLabel(stringResource(R.string.appearance), start = 4.dp)
            ThemePicker(state.theme, vm::setTheme)
            SectionLabel(stringResource(R.string.language), start = 4.dp)
            LanguagePicker(activity)
            SectionLabel(stringResource(R.string.calendar), start = 4.dp)
            CalendarPicker(state.calendar, vm::setCalendar)
            SectionLabel(stringResource(R.string.nav_settings), start = 4.dp)
            SettingSwitch(Icons.Filled.Lock, lockTitle, stringResource(if (canLock) R.string.app_lock_hint else R.string.app_lock_unavailable),
                state.appLock, enabled = canLock) { on ->
                vm.changeAppLock(on) { ok -> confirmPerson(activity, lockTitle, null, ok) }
            }
            SettingSwitch(Icons.Filled.Notifications, stringResource(R.string.reminders), stringResource(R.string.reminders_hint), state.reminders) { on ->
                if (on && Build.VERSION.SDK_INT >= 33 &&
                    ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    notifyPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
                } else vm.setReminders(on)
            }
            SectionLabel(stringResource(R.string.shortcuts), start = 4.dp)
            Text(stringResource(R.string.shortcuts_hint), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 4.dp))
            SectionLabel(stringResource(R.string.about), start = 4.dp)
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(horizontal = 4.dp)) {
                GlowingMark(32.dp)
                Column(Modifier.padding(start = 6.dp)) {
                    Text("StarkLLM ${BuildConfig.VERSION_NAME}", style = MaterialTheme.typography.titleSmall)
                    Text(stringResource(R.string.about_open_source), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            ContactText(Modifier.padding(horizontal = 4.dp))
            Row(Modifier.padding(horizontal = 4.dp, vertical = 8.dp), verticalAlignment = Alignment.Top) {
                Icon(Icons.Filled.Lock, null, Modifier.padding(top = 2.dp).size(14.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(stringResource(R.string.privacy_note), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(start = 8.dp))
            }
        }
    }
}

@Composable
private fun SettingSwitch(icon: ImageVector, title: String, hint: String, checked: Boolean, enabled: Boolean = true, onChange: (Boolean) -> Unit) {
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth()) {
        // the whole row is the switch: TalkBack reads its title, hint and state, and a tap anywhere on it switches
        Row(Modifier.toggleable(value = checked, enabled = enabled, role = Role.Switch, onValueChange = onChange)
            .padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(icon, null, Modifier.size(20.dp), tint = MaterialTheme.colorScheme.primary)
            Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                Text(title, style = MaterialTheme.typography.bodyLarge)
                Text(hint, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Switch(checked = checked, onCheckedChange = null, enabled = enabled)
        }
    }
}

// ---- the app's language

/**
 * The app's own language, as on the PC: the phone's language, or one of the app's ten in their own names, ordered by
 * total speakers (AppLanguage.TAGS). Android 13+ keeps the choice itself; below, the app does (AppLanguage).
 */
@Composable
private fun LanguagePicker(activity: FragmentActivity) {
    val context = LocalContext.current
    val selected = remember { AppLanguage.current(context) }
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth().testTag("language-picker")) {
        Column(Modifier.padding(vertical = 4.dp).selectableGroup()) {
            (listOf("") + AppLanguage.TAGS).forEach { tag ->
                Row(Modifier.fillMaxWidth().testTag("language-${tag.ifEmpty { "system" }}")
                    .selectable(selected = tag == selected, role = Role.RadioButton, onClick = { if (tag != selected) AppLanguage.set(activity, tag) })
                    .heightIn(min = 48.dp)      // a finger's height (the rows were 36 dp; tablet test, 22 Dec 2026)
                    .padding(horizontal = 14.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    RadioButton(selected = tag == selected, onClick = null)
                    Text(if (tag.isEmpty()) stringResource(R.string.language_system) else AppLanguage.NAMES.getValue(tag),
                        style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(start = 12.dp))
                }
            }
        }
    }
}

// ---- the calendar of the dates

private val CALENDAR_NAMES = mapOf(
    CalendarChoice.AUTO to R.string.calendar_auto, CalendarChoice.GREGORY to R.string.calendar_gregory,
    CalendarChoice.PERSIAN to R.string.calendar_persian, CalendarChoice.ISLAMIC to R.string.calendar_islamic,
)

/** The four calendars as one group of choices, each with today as its example */
@Composable
private fun CalendarPicker(selected: CalendarChoice, onSelect: (CalendarChoice) -> Unit) {
    val locale = LocalConfiguration.current.locales[0]
    val today = java.time.LocalDate.now()
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(vertical = 4.dp).selectableGroup()) {
            CalendarChoice.entries.forEach { choice ->
                Row(Modifier.fillMaxWidth().testTag("calendar-${choice.id}")
                    .selectable(selected = choice == selected, role = Role.RadioButton, onClick = { onSelect(choice) })
                    .heightIn(min = 48.dp)
                    .padding(horizontal = 14.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    RadioButton(selected = choice == selected, onClick = null)
                    Column(Modifier.padding(start = 12.dp)) {
                        Text(stringResource(CALENDAR_NAMES.getValue(choice)), style = MaterialTheme.typography.bodyLarge)
                        Text(remember(today, locale, choice) { Dates.show(today, locale, choice) }, style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
    Text(stringResource(R.string.calendar_hint), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(horizontal = 4.dp))
}

// ---- the look (themes of the PC, ui/Themes.kt)

private val THEME_NAMES = mapOf(
    "warm-light" to R.string.theme_warm_light, "warm-dark" to R.string.theme_warm_dark,
    "dark" to R.string.theme_dark, "pink" to R.string.theme_pink, "black" to R.string.theme_black,
    "emerald" to R.string.theme_emerald, "amber" to R.string.theme_amber, "nord" to R.string.theme_nord, "light" to R.string.theme_light,
    "doodle" to R.string.theme_doodle, "doodle-night" to R.string.theme_doodle_night, "flowers" to R.string.theme_flowers,
    "matrix" to R.string.theme_matrix, "stars" to R.string.theme_stars,
    "midnight" to R.string.theme_midnight, "oled" to R.string.theme_oled, "ember" to R.string.theme_ember, "fjord" to R.string.theme_fjord,
    "forest" to R.string.theme_forest, "paper" to R.string.theme_paper, "contrast-dark" to R.string.theme_contrast_dark,
    "contrast-light" to R.string.theme_contrast_light, "rose" to R.string.theme_rose, "mist" to R.string.theme_mist,
    "doodle-plus" to R.string.theme_doodle_plus,
)

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ThemePicker(selected: String, onSelect: (String) -> Unit) {
    val systemDark = isSystemInDarkTheme()
    androidx.compose.foundation.layout.BoxWithConstraints(Modifier.fillMaxWidth()) {
        val gap = 10.dp
        // half a dp less: the three widths, each rounded up to whole pixels, must not push the third tile to the next row
        val tile = (maxWidth - gap * 2) / 3 - 0.5.dp
        FlowRow(horizontalArrangement = Arrangement.spacedBy(gap), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            ThemeTile(themeFor(SYSTEM_THEME, systemDark), stringResource(R.string.theme_system), selected == SYSTEM_THEME, split = true, width = tile) { onSelect(SYSTEM_THEME) }
            THEMES.forEach { t ->
                ThemeTile(t, stringResource(THEME_NAMES[t.id] ?: R.string.theme_dark), selected == t.id, width = tile) { onSelect(t.id) }
            }
        }
    }
}

/** A small picture of the theme: its background (and pattern), a card, a question bubble in its gradient */
@Composable
private fun ThemeTile(t: AppTheme, name: String, selected: Boolean, split: Boolean = false, width: androidx.compose.ui.unit.Dp = 90.dp, onClick: () -> Unit) {
    val border = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant
    // TalkBack reads the name and "selected"; the tiles are one group of choices (radio buttons)
    Column(Modifier.width(width).clip(RoundedCornerShape(14.dp)).selectable(selected = selected, onClick = onClick, role = Role.RadioButton),
        horizontalAlignment = Alignment.CenterHorizontally) {
        Box(
            Modifier.fillMaxWidth().height(62.dp).clip(RoundedCornerShape(14.dp))
                .border(if (selected) 2.dp else 1.dp, border, RoundedCornerShape(14.dp)),
        ) {
            if (split) {
                Row(Modifier.fillMaxSize()) {
                    Box(Modifier.weight(1f).fillMaxHeight().background(THEMES.first { it.id == SYSTEM_LIGHT }.bg))
                    Box(Modifier.weight(1f).fillMaxHeight().background(THEMES.first { it.id == SYSTEM_DARK }.bg))
                }
            } else {
                ThemeBackground(t, Modifier.fillMaxSize())
            }
            Column(Modifier.padding(8.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Box(Modifier.size(width = 48.dp, height = 10.dp).clip(RoundedCornerShape(4.dp)).background(if (split) THEMES.first { it.id == SYSTEM_DARK }.card else t.card))
                Box(Modifier.align(Alignment.End).size(width = 36.dp, height = 10.dp).clip(RoundedCornerShape(4.dp)).background(gradientOf(t)))
                Box(Modifier.size(width = 56.dp, height = 10.dp).clip(RoundedCornerShape(4.dp)).background(if (split) THEMES.first { it.id == SYSTEM_LIGHT }.card else t.card))
            }
            if (selected) {
                Box(Modifier.align(Alignment.TopEnd).padding(5.dp).size(18.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primary),
                    contentAlignment = Alignment.Center) {
                    Icon(Icons.Filled.Check, null, Modifier.size(12.dp), tint = MaterialTheme.colorScheme.onPrimary)
                }
            }
        }
        // the whole name, never "…": as many lines as it needs (the rows of tiles grow with it)
        Text(name, style = themeNameStyle(name, width - 4.dp), textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 6.dp, bottom = 2.dp, start = 2.dp, end = 2.dp).testTag("theme-name"))
    }
}

/** the sizes tried for a theme's name, largest first: the label's own size, then a little smaller */
private val THEME_NAME_SIZES = listOf(1f, 0.9f, 0.8f)
private const val THEME_NAME_LINES = 3

/**
 * How a theme's name is written under its tile of [room] width: whole words only, in at most three lines, at the
 * largest of [THEME_NAME_SIZES] where that works ("Noite estrelada" was "Noite estre-lada", "Rosa cyberpunk neon"
 * ended with "…"). Only a name with a word that is wider than the tile even at the smallest size is hyphenated
 * ("Mitternachtsindigo" at a large text size): it would be cut in the middle of the word without a sign otherwise.
 */
@Composable
internal fun themeNameStyle(name: String, room: androidx.compose.ui.unit.Dp): androidx.compose.ui.text.TextStyle {
    val base = MaterialTheme.typography.labelMedium.copy(
        hyphens = androidx.compose.ui.text.style.Hyphens.None,
        lineBreak = androidx.compose.ui.text.style.LineBreak.Paragraph,
        textAlign = TextAlign.Center,
    )
    val measurer = androidx.compose.ui.text.rememberTextMeasurer()
    val density = androidx.compose.ui.platform.LocalDensity.current
    // one pixel less than the room: the text itself is measured once more and must not come out a hair wider
    val px = with(density) { room.roundToPx() } - 1
    return remember(name, px, base, density) {
        if (px <= 0) return@remember base
        val sizes = THEME_NAME_SIZES.map { if (it == 1f || !base.fontSize.isSp) base else base.copy(fontSize = base.fontSize * it, lineHeight = if (base.lineHeight.isSp) base.lineHeight * it else base.lineHeight) }
        sizes.firstOrNull { style ->
            val r = measurer.measure(name, style, constraints = androidx.compose.ui.unit.Constraints(maxWidth = px))
            r.lineCount <= THEME_NAME_LINES && !hasBrokenWord(r)
        } ?: sizes.last().copy(hyphens = androidx.compose.ui.text.style.Hyphens.Auto)
    }
}

/** Chinese, Japanese and Korean are written without spaces: a line may end between any two of their signs */
private fun Char.wrapsAnywhere() = this in '\u3040'..'\u30FF' || this in '\u3400'..'\u4DBF' || this in '\u4E00'..'\u9FFF' || this in '\uAC00'..'\uD7AF'

/** a line ends in the middle of a word (the word is wider than the line) */
internal fun hasBrokenWord(r: androidx.compose.ui.text.TextLayoutResult): Boolean {
    val t = r.layoutInput.text.text
    return (0 until r.lineCount - 1).map { r.getLineEnd(it) }.any { end ->
        end in 1 until t.length && t[end - 1].isLetter() && t[end].isLetter() && !t[end - 1].wrapsAnywhere() && !t[end].wrapsAnywhere()
    }
}
