package com.starkllm.app

import android.app.LocaleManager
import android.content.Context
import android.content.res.Resources
import android.os.Build
import java.util.Locale

/**
 * The languages in Android's settings, for a dictation: while nothing is chosen on the PC, it looks among them too
 * (docs/dictation-languages.md). Read when somebody dictates, sent to the user's own PC, stored nowhere; the guide says
 * so (help_dictate, help_privacy). The keyboards are not read, as on the iPhone.
 */
internal object PhoneLanguages {
    /** The PC reads at most this many */
    private const val MOST = 12

    /** In the order of Android's list; a language of its own for this app changes nothing */
    fun of(context: Context): List<String> {
        // from Android 13 on the app can have its own language: the phone's list is asked for, not the app's
        val list = (if (Build.VERSION.SDK_INT >= 33) context.getSystemService(LocaleManager::class.java)?.systemLocales else null)
            ?: Resources.getSystem().configuration.locales
        return codes((0 until list.size()).map { list[it] })
    }

    /** Languages without regions, each once, in this order */
    internal fun codes(locales: List<Locale>): List<String> =
        locales.map { it.language }.filter { it.isNotEmpty() && it != "und" && it != "zz" }.distinct().take(MOST)
}
