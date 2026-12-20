package com.starkllm.app

import android.app.LocaleManager
import android.content.Context
import android.content.res.Resources
import android.os.Build
import android.view.inputmethod.InputMethodManager
import java.util.Locale

/**
 * The languages set on this phone, for a dictation: while nothing is chosen on the PC, it looks among them too
 * (docs/dictation-languages.md). Read when somebody dictates, sent to the user's own PC, stored nowhere.
 */
internal object PhoneLanguages {
    /** The PC reads at most this many */
    private const val MOST = 12

    /** Android's language list first, then the languages of the keyboards; a language of its own for this app changes nothing */
    fun of(context: Context): List<String> = merged(system(context), keyboards(context))

    private fun system(context: Context): List<Locale> {
        // from Android 13 on the app can have its own language: the phone's list is asked for, not the app's
        val list = (if (Build.VERSION.SDK_INT >= 33) context.getSystemService(LocaleManager::class.java)?.systemLocales else null)
            ?: Resources.getSystem().configuration.locales
        return (0 until list.size()).map { list[it] }
    }

    /**
     * What Android tells without a permission: the keyboard in use, and others only where Android shows them to the app.
     * A keyboard that keeps its languages to itself is not in it. Without keyboards the dictation goes on all the same.
     */
    @Suppress("DEPRECATION")   // InputMethodSubtype.locale: older keyboards name only "fa_IR"
    private fun keyboards(context: Context): List<String> = try {
        val input = context.getSystemService(InputMethodManager::class.java) ?: return emptyList()
        input.enabledInputMethodList
            .flatMap { input.getEnabledInputMethodSubtypeList(it, true) }
            .filter { it.mode == "keyboard" && !it.isAuxiliary }
            .map { it.languageTag.ifEmpty { it.locale } }
    } catch (e: RuntimeException) {
        android.util.Log.i("StarkLLM", "dictation: the keyboards' languages could not be read")
        emptyList()
    }

    /** Languages without regions, each once, in this order */
    internal fun merged(system: List<Locale>, keyboards: List<String>): List<String> =
        (system.map { it.language } + keyboards.map { Locale.forLanguageTag(it.replace('_', '-')).language })
            .filter { it.isNotEmpty() && it != "und" && it != "zz" }.distinct().take(MOST)
}
