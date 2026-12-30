package com.starkllm.app.ui

import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.QueuedQuestion
import com.starkllm.app.data.onDay
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.material3.Button
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.runtime.withFrameNanos
import android.os.SystemClock
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.clickable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.animation.core.tween
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.FastOutSlowInEasing
import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.pm.PackageManager
import android.net.Uri
import com.starkllm.app.offersReports
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet

import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.material.icons.outlined.Info
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.newChatPlace
import com.starkllm.app.online
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.Workspace
import com.starkllm.app.data.LetterWarning
import com.starkllm.app.data.Urgency
import com.starkllm.app.data.letterWarning
import com.starkllm.app.data.documentSummary
import com.starkllm.app.data.openDeadlines
import com.starkllm.app.data.phoneNow
import com.starkllm.app.data.urgencyOf

// ---- home
@OptIn(ExperimentalMaterial3Api::class)
@Composable
@Suppress("UNUSED_PARAMETER")   // focusAsk: the "Ask" shortcut and tile open a new chat now (MainActivity)
internal fun HomeScreen(state: UiState, vm: AppViewModel, activity: FragmentActivity, openDrawer: () -> Unit, focusAsk: Int) {
    // Today (chat page F on the phone, owner 14 Dec 2026): no question field here. Text shared from another app opens a
    // new chat with the text in its field (ChatScreen takes a draft meant for no chat in particular)
    // (once the workspaces are known: before that it would open the list of workspaces)
    LaunchedEffect(state.draft, state.newChatPlace) { if (state.draft != null && state.draftFor == null && state.newChatPlace != null) vm.startNewChat() }
    // the phone's clock in its own time zone, as the deadlines' states (#668)
    val now = phoneNow()
    val greeting = stringResource(greetingFor(now.hour))
    val compact = isCompactHeight()
    val tabletop = LocalPosture.current.tabletop
    // the big New chat bar at the bottom; a phone held sideways has no room for it: the pencil in the top bar instead
    val bar = !compact || tabletop
    // the PC's state from a hello that was answered (#645): Connecting… / Connected / Not reachable, never an older one
    StarkScaffold(topBar = {
        Bar(stringResource(R.string.home_title), pc = state, dot = state.online, onMenu = openDrawer) {
            if (!bar) {
                WorkspaceChip(state, vm, Modifier)
                IconButton(onClick = vm::startNewChat, modifier = Modifier.testTag("new-chat")) { Icon(Icons.Filled.Edit, stringResource(R.string.new_chat)) }
            }
            IconButton(onClick = vm::refreshAll) { Icon(Icons.Filled.Refresh, stringResource(R.string.refresh)) }
        }
    }) { pad ->
        FoldAware(
            Modifier.padding(pad).consumeWindowInsets(pad).fillMaxSize().imePadding(),
            upper = {
                val page = rememberScrollState().also { LaunchedEffect(state.notice) { if (state.notice != null) it.scrollTo(0) } }   // a new notice is shown from the top
                // pull down to read everything from the PC again
                PullToRefreshBox(isRefreshing = state.busy, onRefresh = vm::refreshAll, modifier = Modifier.weight(1f)) {
                    Column(Modifier.fillMaxSize().fadeBottomWhileMore(page).testTag("home-page").verticalScroll(page).padding(horizontal = 16.dp)) {
                        NoticeCard(state, vm, Modifier.padding(top = 6.dp).testTag("notice"), whole = true)   // moves with the page: fixed above it, it covered half of the date
                        Spacer(Modifier.height(if (compact) 4.dp else 12.dp))
                        // design B: today's date as a violet kicker, the greeting large, Lucy in the connection ring beside it
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                val locale = LocalConfiguration.current.locales[0]
                                val today = remember(locale, state.calendar, now.toLocalDate()) { Dates.show(now.toLocalDate(), locale, state.calendar) }
                                if (!compact) Kicker(today, Modifier.padding(horizontal = 4.dp).testTag("today-date"))
                                Text(greeting, style = (if (compact) MaterialTheme.typography.titleLarge else MaterialTheme.typography.headlineMedium)
                                    .copy(fontWeight = FontWeight.Black),
                                    modifier = Modifier.padding(horizontal = 4.dp).semantics { heading() })
                                if (!compact) {
                                    Text(stringResource(R.string.home_subtitle), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        modifier = Modifier.padding(horizontal = 4.dp, vertical = 4.dp))
                                }
                            }
                            if (!compact) LucyRing(68.dp, live = state.online, description = stringResource(R.string.lucy))
                        }
                        Spacer(Modifier.height(if (compact) 8.dp else 12.dp))
                        // in tabletop posture the camera button is in the lower half, at the hands
                        if (!tabletop) {
                            PhotoLetterButton(state)
                            Spacer(Modifier.height(10.dp))
                        }
                        QueueCard(state, vm)
                        DeadlinesCard(state, vm)
                        Spacer(Modifier.height(10.dp))
                        RecentDocumentsCard(state)
                        RecentChatsCard(state, vm)
                        Spacer(Modifier.height(12.dp))
                    }
                }
            },
            lower = {
                if (tabletop) {
                    Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
                        PhotoLetterButton(state)
                    }
                }
                if (bar) NewChatBar(state, vm)
            },
        )
    }
}

/** "Photograph a letter": the camera app takes the photo (no camera code in StarkLLM for it), the PC reads it */
@Composable
internal fun PhotoLetterButton(state: UiState) {
    val takePhoto = LocalTakePhoto.current
    val target = state.workspace
    val enabled = state.canSend && target != null
    Surface(
        onClick = { if (target != null) takePhoto(target, null) },      // outside a chat: for no particular question
        enabled = enabled,
        shape = CardShape,
        color = MaterialTheme.colorScheme.primaryContainer,
        contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
        modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp).testTag("photo-letter"),
    ) {
        Row(Modifier.padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(40.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primary), contentAlignment = Alignment.Center) {
                Icon(StarkIcons.Camera, null, Modifier.size(22.dp), tint = MaterialTheme.colorScheme.onPrimary)
            }
            Column(Modifier.weight(1f).padding(start = 14.dp)) {
                Text(stringResource(R.string.home_photo), style = MaterialTheme.typography.titleMedium)
                val hint = when {
                    !state.canSend -> problemText(com.starkllm.app.data.Problem.NOT_ALLOWED)
                    target != null -> stringResource(R.string.home_photo_hint, workspaceName(target.name))
                    else -> null
                }
                if (hint != null) Text(hint, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.85f))
            }
        }
    }
}

/** Questions that wait for the PC, and the ones it answered meanwhile */
@Composable
private fun QueueCard(state: UiState, vm: AppViewModel) {
    if (state.queue.isEmpty() && state.answered.isEmpty()) return
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth().padding(bottom = 10.dp).testTag("queue")) {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(StarkIcons.Schedule, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.primary)
                Text(stringResource(R.string.queue_title), style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.weight(1f).padding(start = 8.dp).semantics { heading() })
            }
            state.answered.forEach { a ->
                Row(Modifier.padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Surface(onClick = { vm.openAnswered(a) }, color = Color.Transparent, shape = RoundedCornerShape(8.dp), modifier = Modifier.weight(1f)) {
                        Column(Modifier.padding(vertical = 4.dp)) {
                            Text(bidi(a.question), style = MaterialTheme.typography.bodyMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                            val how = stringResource(when (a.status) {
                                "stopped" -> R.string.answer_stopped
                                "error" -> R.string.answer_failed
                                "incomplete" -> R.string.answer_incomplete
                                "generating" -> R.string.answer_sent_waiting
                                else -> R.string.queue_answered
                            })
                            Text("$how · ${stringResource(R.string.queue_open)}", style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.primary)
                        }
                    }
                    IconButton(onClick = { vm.dismissAnswered(a.id) }) { Icon(Icons.Filled.Close, stringResource(R.string.close), Modifier.size(18.dp)) }
                }
            }
            state.queue.forEach { q ->
                Row(Modifier.padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(bidi(q.text), style = MaterialTheme.typography.bodyMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        val status = when {
                            state.queueSending == q.id -> stringResource(R.string.queue_sending)
                            q.sent -> stringResource(R.string.answer_sent_waiting)
                            q.interrupted -> stringResource(R.string.queue_interrupted)
                            q.failed -> stringResource(R.string.queue_failed)
                            else -> stringResource(R.string.queue_waiting)
                        }
                        Text(listOf(workspaceName(q.workspaceName.ifBlank { state.workspaces?.firstOrNull { it.id == q.workspaceId }?.name.orEmpty() }), status).filter { it.isNotBlank() }.joinToString(" · "), style = MaterialTheme.typography.labelMedium,
                            color = if (q.failed) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
                        // never sent again on its own: only by the user's hand
                        if (q.failed && state.queueSending != q.id) {
                            TextButton(onClick = { vm.sendAgain(q.id) }) { Text(stringResource(R.string.queue_send_again)) }
                        }
                    }
                    if (state.queueSending == q.id) {
                        CircularProgressIndicator(Modifier.padding(12.dp).size(18.dp), strokeWidth = 2.dp)
                    } else {
                        // a question that went out already cannot be cancelled any more: only no longer shown here
                        IconButton(onClick = { vm.cancelQueued(q.id) }) {
                            Icon(Icons.Filled.Close, stringResource(if (q.sent) R.string.close else R.string.queue_cancel), Modifier.size(18.dp))
                        }
                    }
                }
            }
            if (state.queue.isNotEmpty()) {
                Text(stringResource(R.string.queue_hint), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 8.dp))
            }
        }
    }
}

@Composable
private fun DeadlinesCard(state: UiState, vm: AppViewModel) {
    val open = openDeadlines(state.deadlines.orEmpty()).take(3)
    Surface(onClick = { vm.go(Screen.Deadlines) }, shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Filled.DateRange, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.primary)
                Text(stringResource(R.string.nav_deadlines), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f).padding(start = 8.dp))
                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if (open.isEmpty()) {
                Text(stringResource(if (state.deadlines == null) unreadText(state, R.string.deadlines_unread) else R.string.no_deadlines), style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 8.dp))
            }
            open.forEach { d -> DeadlineRow(d, state.calendar) }
            if (state.deadlinesKept) KeptNote(Modifier.padding(top = 6.dp))
        }
    }
}

/**
 * One deadline on the home card, always on two lines: the date and how urgent (in its colour), then sender · amount.
 * The amount is never cut: a long sender gives way (ends with "…") before it.
 */
@Composable
private fun DeadlineRow(d: Deadline, calendar: CalendarChoice) {
    val color = stateColor(d)
    val date = LocalConfiguration.current.locales[0].let { locale -> remember(d.date, locale, calendar) { Dates.deadline(d.date, locale, calendar) } }
    val rel = relativeText(d)
    // two dates (another calendar and the letter's own) and how urgent it is may need a second line
    val longDate = calendar.of(LocalConfiguration.current.locales[0]) != CalendarChoice.GREGORY
    val who = d.sender ?: d.title ?: d.filename
    // fa/ar: a German sender or euro amount is an isolated piece (order stays right); Words.separator: no "·" next to digits
    val (rtl, sep, amount) = LocalConfiguration.current.locales[0].let { Triple(Words.rtl(it), Words.separator(it), d.amount?.let { a -> Words.amount(a, it) }) }
    val piece = { text: String -> if (rtl) Words.isolate(text) else text }
    Row(Modifier.padding(top = 8.dp).testTag("deadline-row"), verticalAlignment = Alignment.Top) {
        Box(Modifier.padding(top = 7.dp).size(8.dp).clip(CircleShape).background(color))
        Column(Modifier.padding(start = 8.dp)) {
            Text(if (rel.isEmpty()) date else "$date$sep$rel", style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold),
                color = color, maxLines = if (longDate) 2 else 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.testTag("deadline-when"))
            if (who != null || amount != null) {
                Row {
                    // two lines for the sender (a long name was cut after one on the phone), then "…"
                    if (who != null) Text(piece(who), style = MaterialTheme.typography.bodyMedium, maxLines = 2, overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false).testTag("deadline-who"))
                    if (amount != null) Text(if (who != null) "$sep${piece(amount)}" else piece(amount), style = MaterialTheme.typography.bodyMedium,
                        maxLines = 1, softWrap = false, modifier = Modifier.testTag("deadline-amount"))
                }
            }
        }
    }
}

/** "Overdue", "Due today", "in 3 days": counted on the phone from the deadline's date, never the number the PC once sent */
@Composable
internal fun relativeText(stored: Deadline): String = stored.onDay(com.starkllm.app.data.phoneToday()).let { d -> when {
    d.done -> ""
    d.state == "overdue" -> stringResource(R.string.deadline_overdue)
    d.state == "today" -> stringResource(R.string.deadline_today)
    else -> Words.digits(pluralStringResource(R.plurals.deadline_in_days, d.days, d.days), LocalConfiguration.current.locales[0])
} }

/** Overdue red, this week amber, later neutral: from the PC's state of the deadline (data/Letters.kt, urgencyOf) */
@Composable
internal fun stateColor(d: Deadline): Color = when (urgencyOf(d)) {
    Urgency.OVERDUE -> MaterialTheme.colorScheme.error
    Urgency.THIS_WEEK -> warningColor()
    Urgency.LATER, Urgency.DONE -> MaterialTheme.colorScheme.onSurfaceVariant
}

/** Amber that is readable on the theme's cards: the PC's amber on light themes, a lighter one on dark themes */
@Composable
internal fun warningColor(): Color = if (MaterialTheme.colorScheme.surfaceContainer.luminance() < 0.5f) AmberOnDark else Amber

@Composable
private fun RecentDocumentsCard(state: UiState) {
    val recent = state.home?.recent.orEmpty().take(3)
    if (recent.isEmpty() && state.inboxCount == null) return
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(StarkIcons.Document, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.primary)
                Text(stringResource(R.string.recent_documents), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f).padding(start = 8.dp))
                val n = state.inboxCount ?: 0
                if (n > 0) {
                    Surface(shape = RoundedCornerShape(8.dp), color = MaterialTheme.colorScheme.primaryContainer) {
                        Text(Words.digits(stringResource(R.string.inbox_new, n), LocalConfiguration.current.locales[0]), style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp))
                    }
                }
            }
            val deadlines = state.deadlines.orEmpty()
            recent.forEach { doc ->
                letterWarning(doc)?.let { LetterWarningTag(it) }
                Text(documentSummary(doc, letterKindText(doc.letterKind), deadlines, LocalConfiguration.current.locales[0]), style = MaterialTheme.typography.bodyMedium,
                    maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = if (letterWarning(doc) == null) 8.dp else 4.dp).testTag("document-row"))
            }
        }
    }
}

/**
 * The PC's warning above a new document: red "Possible scam" (the only red tag), or a calm, neutral "Check before
 * paying" for a letter with a hidden note to AI. TalkBack reads the full explanation.
 */
@Composable
internal fun LetterWarningTag(w: LetterWarning) {
    val scam = w == LetterWarning.SCAM
    val hint = stringResource(if (scam) R.string.tag_scam_hint else R.string.tag_check_hint)
    Surface(
        shape = RoundedCornerShape(8.dp),
        color = if (scam) MaterialTheme.colorScheme.errorContainer else MaterialTheme.colorScheme.surfaceContainerHigh,
        // the scam tag glows red a little (design B): the only red on the card
        border = if (scam) androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.55f)) else null,
        contentColor = if (scam) MaterialTheme.colorScheme.onErrorContainer else MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(top = 10.dp).testTag(if (scam) "tag-scam" else "tag-check")
            .semantics(mergeDescendants = true) { contentDescription = hint },
    ) {
        Row(Modifier.padding(horizontal = 8.dp, vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(if (scam) Icons.Filled.Warning else Icons.Outlined.Info, null, Modifier.size(14.dp))
            Text(stringResource(if (scam) R.string.tag_scam else R.string.tag_check), style = MaterialTheme.typography.labelMedium,
                fontWeight = if (scam) FontWeight.SemiBold else FontWeight.Normal, modifier = Modifier.padding(start = 5.dp))
        }
    }
}

/** The kind of a letter in the app's language; null for a kind the app does not know */
@Composable
internal fun letterKindText(kind: String?): String? {
    val res = when (kind) {
        "debt_collection" -> R.string.kind_debt_collection
        "reminder" -> R.string.kind_reminder
        "fine" -> R.string.kind_fine
        "tax_notice" -> R.string.kind_tax_notice
        "payslip" -> R.string.kind_payslip
        "termination" -> R.string.kind_termination
        "statement" -> R.string.kind_statement
        "invoice" -> R.string.kind_invoice
        "job_offer" -> R.string.kind_job_offer
        "contract" -> R.string.kind_contract
        "invitation" -> R.string.kind_invitation
        "medical" -> R.string.kind_medical
        "price_change" -> R.string.kind_price_change
        "rent_increase" -> R.string.kind_rent_increase
        "payment_notice" -> R.string.kind_payment_notice
        "notice" -> R.string.kind_notice
        "insurance" -> R.string.kind_insurance
        "prize" -> R.string.kind_prize
        "message" -> R.string.kind_message
        else -> return null
    }
    return stringResource(res)
}

@Composable
internal fun WorkspaceChip(state: UiState, vm: AppViewModel, modifier: Modifier, onManage: (() -> Unit)? = null) {
    val workspaces = state.workspaces.orEmpty()
    if (workspaces.isEmpty()) return
    var open by remember { mutableStateOf(false) }
    Box(modifier) {
        Surface(onClick = { open = true }, shape = RoundedCornerShape(10.dp), color = MaterialTheme.colorScheme.surfaceContainer) {
            Row(Modifier.padding(start = 10.dp, end = 6.dp, top = 5.dp, bottom = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(StarkIcons.Folder, null, Modifier.size(14.dp), tint = MaterialTheme.colorScheme.primary)
                Text(workspaceName(state.workspace?.name.orEmpty()), style = MaterialTheme.typography.labelMedium, maxLines = 1,
                    modifier = Modifier.padding(start = 6.dp).widthIn(max = 220.dp), overflow = TextOverflow.Ellipsis)
                Icon(StarkIcons.ExpandMore, null, Modifier.size(16.dp))
            }
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            workspaces.forEach { ws ->
                DropdownMenuItem(
                    text = { Text(workspaceName(ws.name)) },
                    leadingIcon = { if (ws.id == state.workspace?.id) Icon(Icons.Filled.Check, null, Modifier.size(18.dp)) },
                    onClick = { vm.setWorkspace(ws.id); open = false },
                )
            }
            if (onManage != null) {
                DropdownMenuItem(
                    text = { Text(stringResource(R.string.manage_workspaces)) },
                    leadingIcon = { Icon(StarkIcons.Folder, null, Modifier.size(18.dp)) },
                    onClick = { open = false; onManage() },
                )
            }
        }
    }
}

// ---- workspaces and chats

@Composable
internal fun WorkspacesScreen(state: UiState, vm: AppViewModel, openDrawer: () -> Unit) {
    StarkScaffold(topBar = {
        Bar(stringResource(R.string.workspaces), pc = state, onMenu = openDrawer) {
            IconButton(onClick = vm::refreshAll) { Icon(Icons.Filled.Refresh, stringResource(R.string.refresh)) }
        }
    }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize()) {
            if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth()) else Spacer(Modifier.height(4.dp))
            NoticeCard(state, vm)
            val list = state.workspaces
            if (list == null) EmptyHint(stringResource(unreadText(state, R.string.workspaces_unread)))
            if (list != null && list.isEmpty()) {
                Lucy(Modifier.width(120.dp).align(Alignment.CenterHorizontally).padding(top = 24.dp), description = stringResource(R.string.lucy))
                EmptyHint(stringResource(R.string.no_workspaces))
            }
            LazyColumn(contentPadding = PaddingValues(top = 4.dp, bottom = 24.dp)) {
                items(list.orEmpty(), key = { it.id }) { ws ->
                    ListCard(StarkIcons.Folder, workspaceName(ws.name), onClick = { vm.openWorkspace(ws) }) {
                        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
}

@Composable
internal fun ChatsScreen(state: UiState, vm: AppViewModel, screen: Screen.Chats) {
    var toDelete by remember { mutableStateOf<ChatSummary?>(null) }
    StarkScaffold(
        topBar = { Bar(workspaceName(screen.workspace.name), pc = state, onBack = { vm.back() }) },
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = { vm.newChat(screen.workspace) },
                // the button hides its text from TalkBack: the icon says it
                icon = { Icon(Icons.Filled.Add, stringResource(R.string.new_chat)) },
                text = { Text(stringResource(R.string.new_chat), style = MaterialTheme.typography.labelLarge) },
                shape = RoundedCornerShape(16.dp),
            )
        },
    ) { pad ->
        Column(Modifier.padding(pad).fillMaxSize()) {
            if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth()) else Spacer(Modifier.height(4.dp))
            NoticeCard(state, vm)
            SectionLabel(stringResource(R.string.chats))
            val list = state.chats
            if (list == null) EmptyHint(stringResource(unreadText(state, R.string.chats_unread)))
            if (list != null && list.isEmpty()) EmptyHint(stringResource(R.string.no_chats))
            LazyColumn(contentPadding = PaddingValues(bottom = 96.dp)) {
                items(list.orEmpty(), key = { it.id }) { chat ->
                    ListCard(StarkIcons.Chat, chatTitle(chat.title), onClick = { vm.openChat(screen.workspace, chat) }) {
                        if (state.canSend) {
                            IconButton(onClick = { toDelete = chat }) {
                                Icon(Icons.Filled.Delete, stringResource(R.string.delete_chat), Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }
            }
        }
    }
    toDelete?.let { chat ->
        AlertDialog(
            onDismissRequest = { toDelete = null },
            title = { Text(stringResource(R.string.delete_chat), style = MaterialTheme.typography.titleLarge) },
            text = { Text(stringResource(R.string.delete_chat_confirm, chatTitle(chat.title)), style = MaterialTheme.typography.bodyMedium) },
            confirmButton = {
                TextButton(onClick = { vm.deleteChat(screen.workspace, chat); toDelete = null }) {
                    Text(stringResource(R.string.delete), color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = { TextButton(onClick = { toDelete = null }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

// ---- one chat

@Composable
internal fun ChatScreen(state: UiState, vm: AppViewModel, screen: Screen.Chat, activity: FragmentActivity, openDrawer: (() -> Unit)? = null) {
    var input by rememberSaveable { mutableStateOf("") }
    val listState = rememberLazyListState()
    val focus = remember { FocusRequester() } // a new, empty chat: the question field is ready for typing
    val keyboard = LocalSoftwareKeyboardController.current
    // from Home the field may not be laid out yet in the first frame (tablet, 2 of 5 tries): wait for it, then the keyboard
    LaunchedEffect(screen.nonce) { if (screen.chatId == null && state.lines.isEmpty()) repeat(10) { withFrameNanos {}; if (runCatching { focus.requestFocus() }.isSuccess) { keyboard?.show(); return@LaunchedEffect } } }
    // a question of this chat that could not be kept for later
    val open = (state.screen as? Screen.Chat)?.nonce == screen.nonce
    LaunchedEffect(state.draft, open) {
        val back = state.draft
        // or text shared from another app (meant for no chat in particular): a new chat takes it (Today has no field).
        // Only the chat that is open: one that is fading out took the shared text with it (tablet test, 22 Dec 2026)
        if (back != null && takesDraft(screen, open, state.draftFor)) {
            input = withDraft(back, input)
            vm.draftTaken()
        }
    }
    // questions of this chat that wait for the PC (one that went out already is in the chat itself); in a new chat the
    // ones asked in it (#572)
    val waiting = state.queue.filter { !it.sent && (it.id in screen.kept || screen.chatId != null && it.chatId == screen.chatId && it.workspaceId == screen.workspace.id) }
    val waitingQuestion: @Composable (QueuedQuestion, Modifier) -> Unit = { q, modifier ->
        WaitingQuestion(q.text, sending = state.queueSending == q.id, failed = q.failed, interrupted = q.interrupted, modifier = modifier,
            onSendAgain = { vm.sendAgain(q.id) }) { vm.cancelQueued(q.id) }
    }
    // "Sources of this answer" instead of the chat; what the chat was scrolled to last is kept, so Back returns to the same line
    var sources by remember(screen.nonce) { mutableStateOf<AnswerSources?>(null) }
    val photoRows = remember(state.lines) { AnswerSources.photoCheckRows(state.lines) }
    val scrolled = remember(screen.nonce) { mutableStateOf<List<Any?>>(emptyList()) }
    val shown = sources
    if (shown != null) return SourcesPage(shown, chatTitle(screen.title)) { sources = null }
    StarkScaffold(topBar = {
        // chat page F: the menu opens the drawer (the chats, the places); the system's Back returns to where the chat was opened
        Bar(chatTitle(screen.title), subtitle = workspaceName(screen.workspace.name).ifEmpty { null },
            onBack = if (openDrawer == null) ({ vm.back(); Unit }) else null, onMenu = openDrawer) {
            if (screen.chatId != null || state.lines.isNotEmpty()) IconButton(onClick = { vm.newChat(screen.workspace) }, modifier = Modifier.testTag("new-chat")) { Icon(Icons.Filled.Edit, stringResource(R.string.new_chat)) }
        }
    }) { pad ->
        // the bar insets are in pad already: without consumeWindowInsets the keyboard height counted twice
        BoxWithConstraints(Modifier.padding(pad).consumeWindowInsets(pad).fillMaxSize().imePadding()) {
        val room = maxHeight
        // little room for this text size (large text, or the keyboard is open): the notice and the waiting questions are
        // part of the chat and scroll with it; above and below it they covered each other and pushed the field away
        val tight = chatIsTight(room)
        val notice = state.notice.takeIf { tight }
        val rows = state.lines.size + if (tight) waiting.size + (if (notice != null) 1 else 0) else 0
        LaunchedEffect(state.lines.size, state.lines.lastOrNull()?.text?.length, rows, notice) {
            val now = listOf(state.lines.size, state.lines.lastOrNull()?.text?.length, rows, notice)
            if (scrolled.value == now) return@LaunchedEffect
            scrolled.value = now
            // a notice alone is read from its start; a waiting question stays in sight, the notice is above it
            if (notice != null && waiting.isEmpty()) listState.scrollToItem(state.lines.size)
            else if (rows > 0) listState.scrollToItem(rows - 1, Int.MAX_VALUE / 2)
        }
        SayNotice(state)   // once, wherever the notice is and also while it is scrolled away
        // half folded (flex mode): the answers above the fold, the question field below it
        FoldAware(
            Modifier.fillMaxSize(),
            upper = {
                if (!tight) NoticeCard(state, vm, say = false)
                if (state.busy && state.lines.isEmpty()) LinearProgressIndicator(Modifier.fillMaxWidth())
                if (rows == 0 && !state.busy) {
                    EmptyChat(Modifier.weight(1f)) { vm.ask(it) }
                } else {
                    LazyColumn(
                        state = listState,
                        modifier = Modifier.weight(1f).fillMaxWidth(),
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
                        verticalArrangement = Arrangement.spacedBy(18.dp),
                    ) {
                        itemsIndexed(state.lines) { i, line -> if (line.role == "user") Question(line) else Answer(line, photoCheck = i in photoRows, stopping = state.stopping && i == state.lines.lastIndex, onReport = vm.reports::answer.takeIf { state.offersReports }, question = state.lines.getOrNull(i - 1)?.takeIf { it.role == "user" }?.text) { sources = it } }
                        if (notice != null) item { NoticeCard(state, vm, Modifier, whole = true, say = false) }
                        if (tight) items(waiting) { waitingQuestion(it, Modifier) }
                    }
                }
            },
            lower = {
                if (!tight) waiting.forEach { waitingQuestion(it, Modifier.padding(horizontal = 16.dp, vertical = 4.dp)) }
                InputBar(
                    state = state, vm = vm, activity = activity,
                    value = input, onChange = { input = it },
                    target = screen.workspace,
                    onSend = { if (vm.ask(input)) input = "" },
                    focus = focus,
                    maxLines = fieldLines(room),
                )
            },
        )
        }
    }
}
