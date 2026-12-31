package com.starkllm.app

import androidx.annotation.StringRes
import com.starkllm.app.data.AwayWhy
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.EngineStatus
import com.starkllm.app.data.FEATURE_ANSWER_REPORTS
import com.starkllm.app.data.FEATURE_WEB_SEARCH
import com.starkllm.app.data.Hello
import com.starkllm.app.data.Home
import com.starkllm.app.data.Link
import com.starkllm.app.data.PairingInfo
import com.starkllm.app.data.PcStatus
import com.starkllm.app.data.Problem
import com.starkllm.app.data.QueuedQuestion
import com.starkllm.app.data.RecentChat
import com.starkllm.app.data.Transcription
import com.starkllm.app.data.Workspace
import com.starkllm.app.ui.DEFAULT_THEME
import kotlinx.serialization.Serializable

// Small types of the app's state (moved out of AppViewModel.kt, which is at its size budget)

/** the chats the drawer lists: the newest of all workspaces, filtered there by the chosen one (ui/ChatList.kt) */
const val RECENT_CHATS = 60

/** how many workspaces the app asks for their chats at a time */
const val RECENT_WORKSPACES = 8

/**
 * The workspaces whose chats the app reads for the drawer and Today: the chosen one always, then the newest others
 * (#672: the PC lists workspaces oldest first, and the chats of a workspace after the eighth never showed).
 */
internal fun recentSources(workspaces: List<Workspace>, chosenId: Int?, max: Int = RECENT_WORKSPACES): List<Workspace> {
    val chosen = workspaces.firstOrNull { it.id == chosenId } ?: workspaces.firstOrNull()
    return (listOfNotNull(chosen) + workspaces.filter { it.id != chosen?.id }.sortedByDescending { it.id }).take(max)
}

/**
 * The chats the drawer and Today show, newest first: the newest [RECENT_CHATS] of all, and all of the chosen workspace
 * (the drawer lists only those; #672).
 */
internal fun newestChats(all: List<RecentChat>, chosenId: Int?, max: Int = RECENT_CHATS): List<RecentChat> {
    val newest = all.sortedByDescending { it.chat.createdAt }
    val kept = newest.take(max).toSet()
    return newest.filter { it in kept || it.workspace.id == chosenId }
}

/** The chats just read of some workspaces; null: the PC did not give them, so what was read of that workspace before stays */
internal fun UiState.withChats(read: List<Pair<Workspace, List<ChatSummary>?>>, chosenId: Int?): UiState {
    val (given, missing) = read.partition { it.second != null }
    val missingIds = missing.map { it.first.id }.toSet()
    val fresh = given.flatMap { (ws, chats) -> chats.orEmpty().map { RecentChat(ws, it) } }
    return copy(
        recent = newestChats(recent.filter { it.workspace.id in missingIds } + fresh, chosenId),
        chatsRead = given.map { it.first.id }.toSet() + chatsRead.intersect(missingIds),
    )
}

/**
 * Where New chat opens: the chosen workspace. Before the workspaces were ever read (the first start after an update, with
 * the PC off) the one the user chose earlier is known by its number only; a question can wait for it like any other. null:
 * none was chosen, and the app does not guess one, because the question would go to documents the user did not pick.
 */
internal val UiState.newChatPlace: Workspace?
    get() = workspace ?: Workspace(workspaceId).takeIf { workspaces == null && workspaceId > 0 }

/** The workspaces the PC sent; an open chat of a workspace known by its number only gets its name */
internal fun UiState.withWorkspaces(list: List<Workspace>): UiState = copy(
    workspaces = list, workspacesKept = false,
    screen = if (screen is Screen.Chat && screen.workspace.name.isEmpty()) screen.copy(workspace = list.firstOrNull { it.id == screen.workspace.id } ?: screen.workspace) else screen,
)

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

/** Serializable: the open screen is kept in the activity's saved state and opened again after the end of the process (ScreenRestore.kt) */
@Serializable
sealed interface Screen {
    @Serializable data object Pair : Screen
    @Serializable data object Home : Screen
    @Serializable data object Workspaces : Screen
    @Serializable data class Chats(val workspace: Workspace) : Screen
    // nonce: this opening of the chat (an answer still coming in belongs to it), random because waiting questions store it; kept: questions waiting from it while new (#572)
    @Serializable data class Chat(val workspace: Workspace, val chatId: Int?, val title: String, val from: Screen, val nonce: Long = kotlin.random.Random.nextLong(), val kept: List<String> = emptyList()) : Screen
    @Serializable data object Deadlines : Screen
    @Serializable data object ThisPc : Screen
    @Serializable data object Settings : Screen
    @Serializable data object Guide : Screen
    @Serializable data object Documents : Screen
    @Serializable data object Privacy : Screen
}

data class UiState(
    val screen: Screen = Screen.Pair,
    val links: List<Link> = emptyList(),
    val link: Link? = null,
    val hello: Hello? = null,
    val scanned: PairingInfo? = null,
    /** the six digits shown while the computer asks its person to allow this phone (PairMatch); null when not waiting */
    val pairMatch: String? = null,
    val busy: Boolean = false,
    /** the PC took the last request and did not answer: it is there, and what is shown stays */
    val silent: Boolean = false,
    /** a hello is on its way to find out whether the PC can be reached (start, back from the background, Refresh; #645) */
    val checking: Boolean = false,
    /** during that hello: the home network did not answer, the way away from home is tried */
    val checkingAway: Boolean = false,
    /** the last hello did not reach the PC away from home, and the relay said why (null: not known) */
    val awayWhy: AwayWhy? = null,
    /** the PC answered its hello with "engine-not-ready": the computer is there, StarkLLM on it is starting or stopped */
    val engineDown: Boolean = false,
    /** the last hello was refused for too many wrong tries from this phone (429): it passes after about 10 minutes */
    val tooManyTries: Boolean = false,
    val notice: Notice? = null,
    val info: Info? = null,
    val workspaces: List<Workspace>? = null,
    /** [workspaces] are the ones the phone kept from an earlier start (#668): the PC was not asked yet, or not reached */
    val workspacesKept: Boolean = false,
    val chats: List<ChatSummary>? = null,
    val recent: List<RecentChat> = emptyList(),
    /** the workspaces whose chats were read for [recent]: only of these the drawer can say that they have no chats */
    val chatsRead: Set<Int> = emptySet(),
    val lines: List<ChatLine> = emptyList(),
    /** the chat (Screen.Chat.nonce) whose answer is coming in; it goes on when the user leaves that chat */
    val answeringFor: Long? = null,
    /** Stop was pressed for the answer of this chat; the PC is ending it */
    val stoppingFor: Long? = null,
    val home: Home? = null,
    val inboxCount: Int? = null,
    val deadlines: List<Deadline>? = null,
    /** [deadlines] are the open ones the phone kept (#610, #668): they may be out of date */
    val deadlinesKept: Boolean = false,
    val models: List<String> = emptyList(),
    val model: String? = null,
    val workspaceId: Int = 0,
    val useKnowledgeBase: Boolean = false,
    /** the PC also searches the web for the answer (only while it is online; chat.py) */
    val useWebSearch: Boolean = false,
    val pc: PcStatus? = null,
    val engine: EngineStatus? = null,
    val actionRunning: String? = null,
    val uploading: Boolean = false,
    /** names of the documents attached in a chat's message box for its next question, by the chat's mark (FreshUploads) */
    val attached: Map<Long, List<String>> = emptyMap(),
    /** how much of the document is out (0 to 1); null: not known */
    val uploadPart: Float? = null,
    val transcribing: Boolean = false,
    /** dictated text waiting to go into the input field (taken once) */
    val dictated: String? = null,
    /** the last dictation, until its text is sent: the PC may still write it down in another language */
    val dictation: Transcription? = null,
    /** that recording written down again: (the text before, the new text), put into the input field once */
    val redictated: Pair<String, String>? = null,
    val rewriting: Boolean = false,
    /** text shared from another app, waiting for the home screen's question field (taken once) */
    val draft: String? = null,
    /** the chat (Screen.Chat.nonce) whose field gets [draft] too: its question could not be kept */
    val draftFor: Long? = null,
    val appLock: Boolean = false,
    val reminders: Boolean = false,
    /** the look (ui/Themes.kt), as on the PC; Doodle Night unless chosen; "system" follows the phone's dark or light mode */
    val theme: String = DEFAULT_THEME,
    /** the calendar of the dates the app writes */
    val calendar: CalendarChoice = CalendarChoice.AUTO,
    val introSeen: Boolean = true,
    /** questions asked while the PC could not be reached, of this PC, oldest first (QuestionQueue) */
    val queue: List<QueuedQuestion> = emptyList(),
    /** the waiting question that is being sent right now */
    val queueSending: String? = null,
    /** waiting questions the PC answered since the app was opened */
    val answered: List<Answered> = emptyList(),
) {
    val level: String get() = hello?.level ?: "work"
    val answering: Boolean get() = answeringFor != null && (screen as? Screen.Chat)?.nonce == answeringFor
    val stopping: Boolean get() = answering && stoppingFor == answeringFor
    val canSend: Boolean get() = level == "work" || level == "manage"
    val canManage: Boolean get() = level == "manage"
    val workspace: Workspace? get() = workspaces?.firstOrNull { it.id == workspaceId } ?: workspaces?.firstOrNull()
    /** the workspaces were read from the PC since the app started (not only the ones the phone kept) */
    val workspacesRead: Boolean get() = workspaces != null && !workspacesKept
}

/**
 * How the PC can be reached, as the top bar, the drawer and This PC say it (#645). Only a hello that was answered makes it
 * CONNECTED; while one is on its way it is CHECKING (an older answer is not shown as "Connected" meanwhile), and a PC
 * that did not answer it in time is UNREACHABLE.
 */
enum class Reach { NONE, CHECKING, CONNECTED, BUSY, ENGINE_DOWN, TOO_MANY_TRIES, UNREACHABLE }

internal fun reachOf(paired: Boolean, answered: Boolean, silent: Boolean, checking: Boolean, engineDown: Boolean = false, tooManyTries: Boolean = false): Reach = when {
    !paired -> Reach.NONE
    checking -> Reach.CHECKING
    tooManyTries -> Reach.TOO_MANY_TRIES
    engineDown -> Reach.ENGINE_DOWN
    silent -> Reach.BUSY
    answered -> Reach.CONNECTED
    else -> Reach.UNREACHABLE
}

val UiState.reach: Reach get() = reachOf(link != null, hello != null, silent, checking, engineDown, tooManyTries)

/**
 * A hello that failed: not connected; silent (NO_ANSWER) is there and busy; NOT_READY is a computer that answers while
 * StarkLLM on it is starting or stopped (the desktop's phone link answers hello with 503 engine-not-ready then);
 * TOO_MANY_TRIES is a computer that answers and does not take this phone for a while (429 try-later)
 */
internal fun UiState.afterNoHello(problem: Problem?, why: AwayWhy? = null): UiState {
    val silent = problem == Problem.NO_ANSWER
    return copy(hello = if (silent) hello else null, silent = silent, checking = false, engineDown = problem == Problem.NOT_READY,
        tooManyTries = problem == Problem.TOO_MANY_TRIES, awayWhy = why)
}

/** the PC answered its last hello: what needs it (the web search, the live Lucy) may look available */
val UiState.online: Boolean get() = reach == Reach.CONNECTED

/**
 * The Web switch is shown, and a question asks for the web, only when the PC says that it searches the web for a phone.
 * No PC up to 2.8.3 does (phonelink.js drops "use_web_search"): the switch was shown and did nothing (Flip5, 19 Dec 2026).
 */
val UiState.offersWebSearch: Boolean get() = hello?.features.orEmpty().contains(FEATURE_WEB_SEARCH) && pc?.offline != true

/** answers can be reported: the PC says it keeps reports (an older PC: no Report button, no promise it cannot keep) */
val UiState.offersReports: Boolean get() = hello?.features.orEmpty().contains(FEATURE_ANSWER_REPORTS)

/** back after this time in the background, the lists of Today are read again, not only the hello */
internal const val LISTS_OLD_MS = 3 * 60_000L

internal fun listsAreOld(awayMs: Long): Boolean = awayMs >= LISTS_OLD_MS

/**
 * The notice that this phone was removed on the PC stays until the user dismisses it or picks a computer: what happens
 * next for the next paired PC (it starts loading, it cannot be reached) does not cover it (Line T, 26 Dec 2026).
 */
fun UiState.noticeAfter(next: Notice?): Notice? = if (notice?.problem?.removesPairing == true) notice else next
