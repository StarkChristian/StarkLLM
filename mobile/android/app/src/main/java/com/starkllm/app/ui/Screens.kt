package com.starkllm.app.ui

import com.starkllm.app.Notice
import androidx.compose.ui.text.style.TextDirection
import com.starkllm.app.data.SharedFiles
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.platform.LocalView
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Scaffold
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.NavigationDrawerItem
import androidx.compose.material3.NavigationDrawerItemDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.platform.testTag
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.fragment.app.FragmentActivity
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.annotation.StringRes
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.Shared
import com.starkllm.app.UiState
import com.starkllm.app.Reach
import com.starkllm.app.online
import com.starkllm.app.reach
import com.starkllm.app.data.AwayWhy
import com.starkllm.app.data.Hello
import com.starkllm.app.data.Problem
import com.starkllm.app.data.Route
import com.starkllm.app.data.route
import kotlinx.coroutines.launch

internal val CardShape = GlassShape

/** The widest a screen's content gets, in dp: 680 is a comfortable line of text and a card of a sensible size */
internal val MaxContentWidth = 680.dp

/**
 * On a tablet or an unfolded foldable the content is as wide as a phone's at most, centred, with the theme's background
 * at both sides (before, buttons were 2300 px wide and the right half of the screen was empty). A phone is narrower than
 * [MaxContentWidth], so nothing changes for it.
 */
@Composable
internal fun CappedWidth(content: @Composable () -> Unit) {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
        Box(Modifier.widthIn(max = MaxContentWidth).fillMaxSize()) { content() }
    }
}

/** The drawer opened from a chat: the chat's field is left, so the keyboard does not cover the lower half of the drawer */
@Composable
internal fun LeaveFieldWhen(open: Boolean) {
    val focus = LocalFocusManager.current
    LaunchedEffect(open) { if (open) focus.clearFocus() }
}

@Composable
fun StarkApp(vm: AppViewModel, activity: FragmentActivity, shared: Shared?, onSharedDone: () -> Unit, focusAsk: Int, onExit: () -> Unit) {
    val state by vm.state.collectAsStateWithLifecycle()
    val drawer = rememberDrawerState(DrawerValue.Closed)
    val scope = rememberCoroutineScope()
    // a wide window: the list (the drawer's content) beside the page (TwoPane.kt); not while a PC is being paired
    val twoPane = isWideWindow() && state.link != null && state.screen != Screen.Pair
    // the window got wide or narrow (the tablet was turned, the pairing page opened): the drawer is closed
    LaunchedEffect(twoPane) { drawer.snapTo(DrawerValue.Closed) }
    BackHandler {
        if (drawer.isOpen) scope.launch { drawer.close() } else if (!vm.back()) onExit()
    }
    val focus = LocalFocusManager.current
    val openDrawer: () -> Unit = { focus.clearFocus(); scope.launch { drawer.open() } }
    LeaveFieldWhen(drawer.isOpen)   // opened with a swipe
    val topLevel = state.screen in setOf(Screen.Home, Screen.Workspaces, Screen.Deadlines, Screen.ThisPc, Screen.Settings, Screen.Guide,
        Screen.Documents, Screen.Privacy)
    if (!state.introSeen && state.link == null) {
        CappedWidth { IntroScreen(onDone = vm::introDone) }
        return
    }
    val takePhoto = rememberPhotoCamera(vm)
    val posture = rememberPosture(activity)
    CompositionLocalProvider(LocalTakePhoto provides takePhoto, LocalPosture provides posture, LocalNavigate provides vm::go, LocalTwoPane provides twoPane) {
        Box(Modifier.fillMaxSize()) {
            // the theme's background (and pattern) behind every screen, as on the PC
            ThemeBackground(LocalStarkTheme.current)
            TwoPane(twoPane, list = { Drawer(state, vm) {} }) {
            ModalNavigationDrawer(
                drawerState = drawer,
                // also in a chat (chat page F: the menu button there opens it, Back returns to Today)
                gesturesEnabled = (topLevel || state.screen is Screen.Chat) && state.link != null && !twoPane,
                drawerContent = {
                    // beside the list the drawer is empty but as wide as ever: one without a width counted as open, and lay
                    // over the page as soon as it had its content again (pairing page, tablet turned upright; retest 22 Dec)
                    if (twoPane || state.link == null) Spacer(Modifier.width(ListPaneWidth).fillMaxHeight())
                    else Drawer(state, vm, open = !(drawer.isClosed && drawer.targetValue == DrawerValue.Closed)) { scope.launch { drawer.close() } }
                },
            ) {
                AnimatedContent(
                    targetState = state.screen,
                    contentKey = { s ->
                        when (s) {
                            is Screen.Chat -> "chat-${s.nonce}"
                            is Screen.Chats -> "chats-${s.workspace.id}"
                            else -> s.toString()
                        }
                    },
                    transitionSpec = { fadeIn(tween(220)) togetherWith fadeOut(tween(140)) },
                    label = "screens",
                ) { screen ->
                  CappedWidth {
                    when (screen) {
                        Screen.Pair -> PairScreen(state, vm)
                        Screen.Home -> HomeScreen(state, vm, activity, openDrawer, focusAsk)
                        Screen.Workspaces -> WorkspacesScreen(state, vm, openDrawer)
                        is Screen.Chats -> ChatsScreen(state, vm, screen)
                        is Screen.Chat -> ChatScreen(state, vm, (state.screen as? Screen.Chat)?.takeIf { it.nonce == screen.nonce } ?: screen, activity, openDrawer)
                        Screen.Deadlines -> DeadlinesScreen(state, vm, openDrawer)
                        Screen.ThisPc -> ThisPcScreen(state, vm, activity, openDrawer)
                        // before pairing there is no menu: Back returns to the pairing page
                        Screen.Settings -> SettingsScreen(state, vm, activity, openDrawer, onBack = if (state.link == null) ({ vm.back(); Unit }) else null)
                        Screen.Guide -> GuideScreen(openDrawer)
                        Screen.Documents -> DocumentsScreen(state, vm, openDrawer)
                        Screen.Privacy -> PrivacyScreen(state, vm, activity, openDrawer)
                    }
                  }
                }
            }
            }
        }
    }
    // a page inside a screen (Sources.kt) has its own Back; an open drawer, opened later, goes first
    if (drawer.isOpen) BackHandler { scope.launch { drawer.close() } }
    if (shared != null) SharedDialog(state, vm, shared, onSharedDone)
    state.info?.let { info ->
        // a short message at the top of the screen (a system toast sat at the bottom, on top of the button it was about)
        val text = stringResource(info.text, workspaceName(info.arg))
        LaunchedEffect(info) {
            delay(INFO_SHOWN_MS)
            vm.dismissInfo()
        }
        CappedWidth { InfoBanner(text, onDismiss = vm::dismissInfo) }
    }
}

/** A short message at the top of the screen, read out by TalkBack when it appears */
@Composable
internal fun InfoBanner(text: String, onDismiss: () -> Unit) {
    Box(Modifier.fillMaxSize().statusBarsPadding().padding(horizontal = 16.dp, vertical = 8.dp), contentAlignment = Alignment.TopCenter) {
        Surface(
            shape = RoundedCornerShape(14.dp),
            color = MaterialTheme.colorScheme.inverseSurface,
            contentColor = MaterialTheme.colorScheme.inverseOnSurface,
            shadowElevation = 6.dp,
            modifier = Modifier.testTag("info-banner").semantics { liveRegion = LiveRegionMode.Polite },
        ) {
            Row(Modifier.padding(start = 16.dp, top = 4.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(text, Modifier.weight(1f).padding(vertical = 8.dp), style = MaterialTheme.typography.bodyMedium)
                IconButton(onClick = onDismiss) { Icon(Icons.Filled.Close, stringResource(R.string.close), Modifier.size(18.dp)) }
            }
        }
    }
}

private const val INFO_SHOWN_MS = 5_000L

// ---- the drawer: ui/Drawer.kt

@Composable
internal fun StatusLine(state: UiState) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.padding(end = 6.dp).size(7.dp).clip(CircleShape).background(if (state.online) Connected else MaterialTheme.colorScheme.outline))
        Text(
            stringResource(reachText(state.reach, state.hello, away = state.checkingAway, why = state.awayWhy) ?: R.string.not_connected),
            style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

// ---- small parts shared by the screens

/** The StarkLLM mark on its dark tile, as in the launcher icon */
@Composable
internal fun Mark(size: Dp) {
    // a hairline keeps the dark tile visible on the dark theme
    Box(
        Modifier.size(size).clip(RoundedCornerShape(size * 0.28f)).background(Night)
            .border(BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant), RoundedCornerShape(size * 0.28f)),
        contentAlignment = Alignment.Center,
    ) {
        Image(painterResource(R.mipmap.ic_launcher_foreground), contentDescription = null, modifier = Modifier.size(size * 1.4f))
    }
}

@Composable
internal fun problemText(problem: Problem?): String = stringResource(
    when (problem) {
        Problem.UNREACHABLE -> R.string.error_unreachable
        Problem.UNREACHABLE_AWAY -> R.string.error_unreachable_away
        Problem.WRONG_PC -> R.string.error_wrong_pc
        Problem.CODE_CLOSED -> R.string.error_code_closed
        Problem.WRONG_CODE -> R.string.error_wrong_code
        Problem.TOO_MANY_DEVICES -> R.string.error_too_many
        Problem.UNPAIRED -> R.string.error_unpaired
        Problem.PC_OFFLINE -> R.string.error_pc_offline
        Problem.PC_LOCKED -> R.string.error_pc_locked
        Problem.NOT_SIGNED_IN -> R.string.several_accounts
        Problem.NOT_ALLOWED -> R.string.error_not_allowed
        Problem.AWAY_OFF -> R.string.error_away_off
        Problem.PAIR_AT_HOME -> R.string.error_pair_at_home
        Problem.PAIR_REFUSED -> R.string.error_pair_refused
        Problem.PAIR_TIMEOUT -> R.string.error_pair_timeout
        Problem.PAIR_BUSY -> R.string.error_pair_busy
        Problem.SENT -> R.string.error_sent
        Problem.NO_ANSWER, Problem.NOT_READY -> R.string.error_no_answer
        Problem.TOO_MANY_TRIES -> R.string.error_too_many_tries
        Problem.FILE_UNREADABLE -> R.string.share_refused
        Problem.NO_SPACE -> R.string.upload_no_space
        Problem.TOO_LARGE -> R.string.upload_too_large
        Problem.SERVER, null -> R.string.error_server
    }
)

@Composable
private fun noticeText(notice: Notice): String = when {
    notice.notACode -> stringResource(R.string.not_a_starkllm_code)
    notice.text != null -> stringResource(notice.text, notice.arg)
    else -> problemText(notice.problem)
}

/** A notice appears without a touch: TalkBack says it (infos are toasts, which TalkBack reads on its own) */
@Composable
internal fun SayNotice(state: UiState) {
    val notice = state.notice ?: return
    val text = noticeText(notice)
    val view = LocalView.current
    @Suppress("DEPRECATION")        // a live region is announced when its text changes, not when it appears
    LaunchedEffect(notice) { view.announceForAccessibility(text) }
}

/** [whole]: in a list that scrolls itself, so the notice does not; [say]: false where the screen calls [SayNotice] */
@Composable
internal fun NoticeCard(state: UiState, vm: AppViewModel, modifier: Modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp),
                        whole: Boolean = false, say: Boolean = true) {
    val notice = state.notice ?: return
    if (say) SayNotice(state)
    val text = noticeText(notice)
    val compact = isCompactHeight()
    Surface(
        color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.92f),
        contentColor = MaterialTheme.colorScheme.onErrorContainer,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.35f)),
        shape = GlassShape,
        modifier = Modifier.fillMaxWidth().then(modifier),
    ) {
        Row(Modifier.padding(start = 12.dp, top = 4.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Filled.Warning, contentDescription = null, modifier = Modifier.size(18.dp))
            // a long notice scrolls and leaves room for the screen: in a low window (a phone held sideways) all of it, else
            // its text (large text: it filled the whole screen)
            Column(Modifier.weight(1f).let { m -> if (compact && !whole) m.heightIn(max = 88.dp).verticalScroll(rememberScrollState()) else m }
                .padding(horizontal = 10.dp, vertical = 8.dp)) {
                val third = (LocalConfiguration.current.screenHeightDp / 3).dp
                Text(text, style = MaterialTheme.typography.bodyMedium,
                    modifier = if (compact || whole) Modifier else Modifier.heightIn(max = third).verticalScroll(rememberScrollState()))
                notice.again?.let { again ->
                    TextButton(onClick = { vm.dismissNotice(); again() }, contentPadding = PaddingValues(0.dp)) {
                        Text(stringResource(R.string.try_again), color = MaterialTheme.colorScheme.onErrorContainer)
                    }
                }
            }
            IconButton(onClick = vm::dismissNotice) { Icon(Icons.Filled.Close, stringResource(R.string.close), Modifier.size(18.dp)) }
        }
    }
}

/**
 * Top bar: back arrow, or the menu on the main screens; a subtitle (with a "connected" dot). pc: the line says the PC's
 * name and whether it can be reached ("Topol · Not reachable"; #645, #668); a long name is shortened, never the state.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun Bar(
    title: String,
    subtitle: String? = null,
    pc: UiState? = null,
    dot: Boolean = false,
    onBack: (() -> Unit)? = null,
    onMenu: (() -> Unit)? = null,
    actions: @Composable () -> Unit = {},
) {
    TopAppBar(
        title = {
            Column {
                // the screen's name is a heading: TalkBack's "headings" navigation starts on it
                Text(title, style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold), maxLines = 1, overflow = TextOverflow.Ellipsis,
                    modifier = if (title.isNotBlank()) Modifier.semantics { heading() } else Modifier)
                val name = pc?.link?.pcName?.let { bidi(it) }
                val state = pc?.let { s -> reachText(s.reach, s.hello, short = true, away = s.checkingAway, why = s.awayWhy)?.let { stringResource(it) } }
                if (subtitle != null || name != null || state != null) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        val line = MaterialTheme.typography.labelMedium
                        val color = MaterialTheme.colorScheme.onSurfaceVariant
                        if (dot) Box(Modifier.padding(end = 6.dp).size(7.dp).clip(CircleShape).background(Connected))
                        if (subtitle != null) Text(subtitle, style = line, color = color, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        // the state is measured first and kept whole; the name takes the room that is left
                        if (name != null) Text(name, style = line, color = color, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false).testTag("bar-pc-name"))
                        if (state != null) Text(if (name != null) " · $state" else state, style = line, color = color, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.testTag("bar-pc-state"))
                    }
                }
            }
        },
        navigationIcon = {
            when {
                onBack != null -> IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.back)) }
                onMenu != null && !LocalTwoPane.current -> IconButton(onClick = onMenu) { Icon(Icons.Filled.Menu, stringResource(R.string.menu)) }
            }
        },
        actions = { actions() },
        colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent, scrolledContainerColor = Color.Transparent),
    )
}

@Composable
internal fun SectionLabel(text: String, start: Dp = 20.dp) {
    Text(
        text.uppercase(),
        style = MaterialTheme.typography.labelSmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        // a heading for TalkBack: swiping by headings jumps from section to section
        modifier = Modifier.padding(start = start, end = 20.dp, top = 12.dp, bottom = 8.dp).semantics { heading() },
    )
}

/** A row of a list: icon on a tinted tile, text, and an end slot */
@Composable
internal fun ListCard(icon: ImageVector, title: String, subtitle: String? = null, onClick: () -> Unit,
                      modifier: Modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp), end: @Composable () -> Unit) {
    Surface(
        onClick = onClick,
        shape = CardShape,
        color = glassFill(), border = glassBorder(),
        modifier = Modifier.fillMaxWidth().then(modifier),
    ) {
        Row(Modifier.padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(38.dp).clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.primaryContainer)
                    .border(1.dp, brand().copy(alpha = 0.18f), RoundedCornerShape(12.dp)),
                contentAlignment = Alignment.Center,
            ) { Icon(icon, null, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.onPrimaryContainer) }
            Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                // a workspace name or a hint may be long and the phone's text large: it wraps, it is not cut after a line or two
                Text(title, style = MaterialTheme.typography.bodyLarge, maxLines = 4, overflow = TextOverflow.Ellipsis)
                if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 3, overflow = TextOverflow.Ellipsis)
            }
            end()
        }
    }
}

@Composable
internal fun EmptyHint(text: String) {
    Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(horizontal = 20.dp, vertical = 8.dp))
}

// ---- a file or a passage of text shared from another app

@Composable
private fun SharedDialog(state: UiState, vm: AppViewModel, shared: Shared, onDone: () -> Unit) {
    val context = LocalContext.current
    val workspaces = state.workspaces.orEmpty()
    var asDocument by remember(shared) { mutableStateOf(false) }
    AlertDialog(
        onDismissRequest = onDone,
        title = { Text(stringResource(R.string.share_title), style = MaterialTheme.typography.titleLarge) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                val fallback = stringResource(R.string.document_fallback)
                val name = remember(shared, fallback) {
                    if (shared.text != null) SharedFiles.nameOfText(shared.text, fallback) else shared.uri?.let { nameOf(context, it) } ?: fallback
                }
                Text(if (shared.text != null && !asDocument) shared.text else name, style = MaterialTheme.typography.bodyMedium.copy(textDirection = TextDirection.Content),
                    color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 4, overflow = TextOverflow.Ellipsis)
                when {
                    state.link == null -> Text(stringResource(R.string.share_not_paired), style = MaterialTheme.typography.bodyMedium)
                    // a passage of text: to ask about it, or to keep it on the PC
                    shared.text != null && !asDocument -> {
                        TextButton(onClick = { vm.sharedText(shared.text); onDone() }) { Text(stringResource(R.string.share_ask)) }
                        TextButton(onClick = { asDocument = true }) { Text(stringResource(R.string.share_as_document)) }
                    }
                    !state.canSend -> Text(problemText(Problem.NOT_ALLOWED), style = MaterialTheme.typography.bodyMedium)
                    // the PC was not asked yet, or is not there
                    state.workspaces == null -> Text(if (state.busy || state.notice == null) stringResource(R.string.loading) else problemText(state.notice.problem),
                        style = MaterialTheme.typography.bodyMedium)
                    workspaces.isEmpty() -> Text(stringResource(R.string.no_workspaces), style = MaterialTheme.typography.bodyMedium)
                    else -> workspaces.forEach { ws ->
                        TextButton(onClick = {
                            val body = shared.text?.toRequestBody("text/plain; charset=utf-8".toMediaType()) ?: shared.uri?.let { UriBody(context, it, shared.mime) }
                            if (body != null) vm.upload(ws, name, body)
                            onDone()
                        }) { Text(workspaceName(ws.name)) }
                    }
                }
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(onClick = onDone) { Text(stringResource(R.string.cancel)) } },
    )
}

/**
 * A screen on the theme's background (ThemeBackground under the whole app shows through). The floating pill of design B
 * is gone (chat page F, 14 Dec 2026): the drawer is the one way between the places.
 */
@Composable
internal fun StarkScaffold(
    topBar: @Composable () -> Unit = {},
    bottomBar: @Composable () -> Unit = {},
    floatingActionButton: @Composable () -> Unit = {},
    content: @Composable (PaddingValues) -> Unit,
) = Scaffold(
    topBar = topBar, bottomBar = bottomBar, floatingActionButton = floatingActionButton,
    // transparent, so the theme's pattern shows; the text colour must then be given (it would be black)
    containerColor = Color.Transparent, contentColor = MaterialTheme.colorScheme.onBackground, content = content,
)

/**
 * What the top bar and the drawer say about the PC (#645): "Connecting…" while a hello is on its way, "Connected" (and
 * how) only after one was answered, "Busy or not answering", or "Not reachable". null: no PC is paired.
 */
@StringRes
internal fun reachText(reach: Reach, hello: Hello?, short: Boolean = false, away: Boolean = false, why: AwayWhy? = null): Int? = when (reach) {
    Reach.NONE -> null
    Reach.CHECKING -> if (away) R.string.pc_checking_away else R.string.pc_checking      // away: the home network did not answer
    Reach.CONNECTED -> connectedText(hello)
    Reach.BUSY -> R.string.connection_busy
    Reach.ENGINE_DOWN -> if (short) R.string.pc_engine_down_short else R.string.pc_engine_down   // short: the top bar
    Reach.TOO_MANY_TRIES -> if (short) R.string.pc_too_many_tries_short else R.string.pc_too_many_tries
    // away from home, and the relay said why (item 18); short: the top bar, the reason alone
    Reach.UNREACHABLE -> when (why) {
        AwayWhy.PC_NOT_ONLINE -> if (short) R.string.pc_not_online_short else R.string.pc_unreachable_pc_not_online
        AwayWhy.NO_INTERNET -> if (short) R.string.no_internet_short else R.string.pc_unreachable_no_internet
        AwayWhy.RELAY_DOWN -> if (short) R.string.relay_down_short else R.string.pc_unreachable_relay_down
        null -> R.string.pc_unreachable
    }
}

/** "Connected", "Connected · away · direct" or "Connected · away · via relay": the way the last answer came */
@StringRes
internal fun connectedText(hello: Hello?): Int = when (hello?.route) {
    Route.DIRECT -> R.string.connected_away_direct
    Route.RELAY -> R.string.connected_away
    else -> R.string.connected
}
