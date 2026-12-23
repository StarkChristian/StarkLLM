package com.starkllm.app.data

import android.content.SharedPreferences

/**
 * Texts read from the PC that stay on this phone (the open deadlines, the workspaces), encrypted with [box]. They are a
 * copy: when one cannot be read or written (the key is gone, the Keystore fails), it counts as never kept and is read
 * from the PC again. Nothing here throws, the widget and the reminders use it too.
 *
 * Versions until December 2026 kept them under the same names without encryption. [get] and [put] move such a text: first the
 * encrypted one is written and read back, then the old one goes, so an app that ends in between loses nothing.
 */
class KeptTexts(private val prefs: SharedPreferences, private val box: Box) {
    /** null: not kept, or it can no longer be read */
    fun get(name: String): String? = synchronized(LOCK) {
        val sealed = open(name)
        val old = prefs.getString(name, null) ?: return sealed
        if (sealed != null || seal(name, old)) prefs.edit().remove(name).commit()
        sealed ?: old
    }

    /** a text that cannot be encrypted is not kept at all, and the one before it goes too: it is out of date now */
    fun put(name: String, text: String): Unit = synchronized(LOCK) {
        if (!seal(name, text)) {
            if (encrypt(text) == null) runCatching { box.destroy() }       // a key that no longer works: a new one is made
            if (!seal(name, text)) return remove(name)
        }
        if (prefs.contains(name)) prefs.edit().remove(name).commit()
    }

    fun remove(name: String): Unit = synchronized(LOCK) {
        prefs.edit().remove(name).remove(SEALED + name).commit()
    }

    /** moves what an earlier version left without encryption; [names] says which texts these are */
    fun moveOld(names: (String) -> Boolean) {
        prefs.all.keys.filter(names).forEach { get(it) }
    }

    private fun seal(name: String, text: String): Boolean =
        encrypt(text)?.let { prefs.edit().putString(SEALED + name, it).commit() } ?: false

    /** null: the Keystore does not work, or what it made cannot be read back */
    private fun encrypt(text: String): String? = runCatching {
        val (cipherText, iv) = box.seal(text)
        check(box.open(cipherText, iv) == text)
        "$iv $cipherText"
    }.getOrNull()

    private fun open(name: String): String? = prefs.getString(SEALED + name, null)?.let { raw ->
        runCatching { box.open(raw.substringAfter(' '), raw.substringBefore(' ')) }.getOrNull()
    }

    private companion object {
        const val SEALED = "sealed:"
        /** the app, the widget and the reminders each have their own object, in one process */
        val LOCK = Any()
    }
}
