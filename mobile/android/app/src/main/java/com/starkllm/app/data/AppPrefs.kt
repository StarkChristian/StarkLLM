package com.starkllm.app.data

import android.content.Context
import com.starkllm.app.ui.ChatLayout
import com.starkllm.app.ui.DEFAULT_THEME
import kotlinx.serialization.builtins.ListSerializer
import java.time.LocalDate

/**
 * The phone's own settings and small caches: app lock, reminders, the chosen workspace and model, the deadlines the
 * home-screen widget shows, the workspaces of each PC, and which reminders were already shown. The deadlines quote
 * letters: they and the workspaces are encrypted (KeptTexts). Nothing here is in a backup. What is kept is listed in
 * docs/android-companion.md, "Stored on the phone".
 */
class AppPrefs(context: Context, box: Box = KeystoreBox("starkllm_kept")) {
    private val prefs = context.getSharedPreferences("app", Context.MODE_PRIVATE)
    private val kept = KeptTexts(prefs, box)
    private val deadlines = ListSerializer(Deadline.serializer())
    private val workspaces = ListSerializer(Workspace.serializer())

    init {
        kept.moveOld { it == DEADLINES || it.startsWith(WORKSPACES) }
    }

    var appLock: Boolean
        get() = prefs.getBoolean("appLock", false)
        set(v) { prefs.edit().putBoolean("appLock", v).apply() }

    /**
     * The chosen theme (ui/Themes.kt). Only a pick in the settings writes it, so nothing saved means nobody chose: that
     * gives DEFAULT_THEME, Doodle Night as on the PC and iPhone (1 Jan 2027). A saved theme stays, "Automatic" included.
     */
    var theme: String
        get() = (prefs.getString("theme", null) ?: DEFAULT_THEME).let { if (it == "glass") "midnight" else it }
        set(v) { prefs.edit().putString("theme", v).apply() }

    /**
     * The layout of the chat on this device (ui/ChatLayout.kt), apart from the colours (theme): F, "standard", for now;
     * Paper and Focus come later as choices. Stored here only, not sent to the PC (owner, 14 Dec 2026: per device).
     */
    var layout: ChatLayout
        get() = ChatLayout.of(prefs.getString("layout", null))
        set(v) { prefs.edit().putString("layout", v.id).apply() }

    /** the app's own language below Android 13 (a language tag, "" = the phone's); from 13 on Android keeps it (AppLanguage) */
    var language: String
        get() = prefs.getString("language", "") ?: ""
        set(v) { prefs.edit().putString("language", v).apply() }

    /** the calendar of the dates the app writes */
    var calendar: CalendarChoice
        get() = CalendarChoice.of(prefs.getString("calendar", null))
        set(v) { prefs.edit().putString("calendar", v.id).apply() }

    /** the short introduction was shown (first start) */
    var introSeen: Boolean
        get() = prefs.getBoolean("introSeen", false)
        set(v) { prefs.edit().putBoolean("introSeen", v).apply() }

    var reminders: Boolean
        get() = prefs.getBoolean("reminders", false)
        set(v) { prefs.edit().putBoolean("reminders", v).apply() }

    var workspaceId: Int
        get() = prefs.getInt("workspaceId", 0)
        set(v) { prefs.edit().putInt("workspaceId", v).apply() }

    /** null: the PC's default model */
    var model: String?
        get() = prefs.getString("model", null)
        set(v) { prefs.edit().putString("model", v).apply() }

    var useKnowledgeBase: Boolean
        get() = prefs.getBoolean("kb", false)
        set(v) { prefs.edit().putBoolean("kb", v).apply() }

    /** the PC also searches the web (the switch beside +), off unless turned on */
    var useWebSearch: Boolean
        get() = prefs.getBoolean("web", false)
        set(v) { prefs.edit().putBoolean("web", v).apply() }

    /**
     * The open deadlines last seen (widget, reminders, Today and Deadlines while the PC cannot be reached), most pressing
     * first, their states counted for today on this phone ([onDay])
     */
    var cachedDeadlines: List<Deadline>
        get() = readDeadlines().orEmpty().let { openDeadlines(onDay(it)) }
        set(v) = kept.put(DEADLINES, json.encodeToString(deadlines, v))

    /**
     * deadlines of the PC in use were read and kept, and can still be read ([cachedDeadlines]; an empty list then means
     * none are open)
     */
    val deadlinesKept: Boolean get() = readDeadlines() != null

    private fun readDeadlines(): List<Deadline>? =
        kept.get(DEADLINES)?.let { runCatching { json.decodeFromString(deadlines, it) }.getOrNull() }

    /** another PC is used now: its deadlines are not the ones of the PC in use */
    fun forgetDeadlines() {
        kept.remove(DEADLINES)
    }

    /**
     * The workspaces of a paired PC as last read from it (#668): with the PC out of reach, New chat still opens a chat in
     * the workspace used last, and its question waits on the phone. null: never read.
     */
    fun workspacesOf(pcId: String): List<Workspace>? =
        kept.get(WORKSPACES + pcId)?.let { runCatching { json.decodeFromString(workspaces, it) }.getOrNull() }

    fun keepWorkspaces(pcId: String, list: List<Workspace>) {
        kept.put(WORKSPACES + pcId, json.encodeToString(workspaces, list))
    }

    fun forgetWorkspaces(pcId: String) {
        kept.remove(WORKSPACES + pcId)
    }

    /** the app has asked for this permission before (Android then no longer shows its prompt after "don't ask again") */
    fun askedFor(permission: String): Boolean = prefs.getBoolean("asked:$permission", false)

    fun markAsked(permission: String) {
        prefs.edit().putBoolean("asked:$permission", true).apply()
    }

    /** a reminder is shown once per deadline and day */
    fun alreadyReminded(key: String, today: String): Boolean = prefs.getString("reminded:$key", null) == today

    fun markReminded(key: String, today: String) {
        prefs.edit().putString("reminded:$key", today).apply()
    }

    private companion object {
        const val DEADLINES = "deadlines"
        const val WORKSPACES = "workspaces:"
    }
}

/** Overdue for at most this many days: still pressing (reminders, first lines of the home card and the widget) */
const val RECENT_OVERDUE_DAYS = 14

/**
 * The open deadlines, most pressing first: due today, then the next days (nearest first), then what became overdue in
 * the last two weeks (newest first), then later ones, then older overdue ones (newest first). The home card and the
 * widget show the first lines, the reminders follow the same order (#573, tablet round 14 Dec 2026: the home card
 * began with overdue lines from February while the invoice due today was not on it).
 */
fun openDeadlines(all: List<Deadline>, today: LocalDate = phoneToday()): List<Deadline> =
    all.filter { !it.done }.map { it.onDay(today) }.sortedWith(PRESSING_FIRST)

/** The one order of deadlines, most pressing first (see openDeadlines); the home card, the widget and the shade use it */
val PRESSING_FIRST: Comparator<Deadline> = run {
    fun rank(d: Deadline) = when {
        d.state == "today" -> 0
        d.state == "soon" -> 1
        d.state == "overdue" && kotlin.math.abs(d.days) <= RECENT_OVERDUE_DAYS -> 2
        d.state == "upcoming" -> 3
        d.state == "overdue" -> 4
        else -> 5
    }
    // overdue: the newest first (fewest days past, then the later date); the others: the nearest first
    val overdue = { d: Deadline -> d.state == "overdue" }
    compareBy<Deadline>({ rank(it) }, { if (overdue(it)) "" else it.date }, { if (overdue(it)) kotlin.math.abs(it.days) else it.days })
        .thenByDescending { if (overdue(it)) it.date else "" }
}
