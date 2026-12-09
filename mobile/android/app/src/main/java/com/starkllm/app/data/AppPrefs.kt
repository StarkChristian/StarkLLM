package com.starkllm.app.data

import android.content.Context
import com.starkllm.app.ui.DEFAULT_THEME
import kotlinx.serialization.builtins.ListSerializer

/**
 * The phone's own settings and small caches: app lock, reminders, the chosen workspace and model, the deadlines the
 * home-screen widget shows, and which reminders were already shown. Nothing here is secret; nothing leaves the phone.
 */
class AppPrefs(context: Context) {
    private val prefs = context.getSharedPreferences("app", Context.MODE_PRIVATE)
    private val deadlines = ListSerializer(Deadline.serializer())

    var appLock: Boolean
        get() = prefs.getBoolean("appLock", false)
        set(v) { prefs.edit().putBoolean("appLock", v).apply() }

    /**
     * The chosen theme (ui/Themes.kt). Only a pick in the settings writes it, so nothing saved means nobody chose: that
     * gives DEFAULT_THEME, Doodle Night (2.8.1; up to 2.8.0 it was "system"). A saved "system" was picked and stays.
     */
    var theme: String
        get() = (prefs.getString("theme", null) ?: DEFAULT_THEME).let { if (it == "glass") "midnight" else it }
        set(v) { prefs.edit().putString("theme", v).apply() }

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

    /** the open deadlines last seen (widget, reminders), soonest first */
    var cachedDeadlines: List<Deadline>
        get() = prefs.getString("deadlines", null)?.let { runCatching { json.decodeFromString(deadlines, it) }.getOrNull() }.orEmpty()
        set(v) { prefs.edit().putString("deadlines", json.encodeToString(deadlines, v)).apply() }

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
}

/** The open deadlines worth a look, soonest first (overdue, today, within a week, later) */
fun openDeadlines(all: List<Deadline>): List<Deadline> {
    val order = listOf("overdue", "today", "soon", "upcoming")
    return all.filter { !it.done }.sortedWith(compareBy({ order.indexOf(it.state).let { i -> if (i < 0) 9 else i } }, { it.date }))
}
