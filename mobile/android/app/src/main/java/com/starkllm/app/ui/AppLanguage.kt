package com.starkllm.app.ui

import android.app.Activity
import android.app.LocaleManager
import android.content.Context
import android.content.res.Configuration
import android.os.Build
import android.os.LocaleList
import com.starkllm.app.data.AppPrefs
import java.util.Locale

/**
 * The app's language, chosen in Settings, independent of the phone's. From Android 13 on Android keeps the choice (per-app
 * language, res/xml/locales_config.xml; it is also in the system's App languages screen); below, the app keeps it and
 * wraps the activity's context with it (MainActivity.attachBaseContext).
 */
object AppLanguage {
    /** The app's languages by total number of speakers, largest first (owner, 2 Dec; as in locales_config.xml) */
    val TAGS = listOf("en", "zh-CN", "es", "ar", "fr", "de", "ja", "tr", "fa", "it")

    /** Each language in its own name, so it can be found whatever the app's language is now */
    val NAMES = mapOf(
        "en" to "English", "zh-CN" to "\u4e2d\u6587", "es" to "Español", "ar" to "\u0627\u0644\u0639\u0631\u0628\u064a\u0629",
        "fr" to "Français", "de" to "Deutsch", "ja" to "\u65e5\u672c\u8a9e", "tr" to "Türkçe",
        "fa" to "\u0641\u0627\u0631\u0633\u06cc", "it" to "Italiano",
    )

    /** The chosen language tag, "" for the phone's language */
    fun current(context: Context): String =
        if (Build.VERSION.SDK_INT >= 33) {
            val list = context.getSystemService(LocaleManager::class.java)?.applicationLocales
            if (list == null || list.isEmpty) "" else match(list[0])
        } else canonical(AppPrefs(context).language)

    /** Use [tag] ("" = the phone's language). Android 13+ recreates the activity itself; below the activity is recreated here. */
    fun set(activity: Activity, tag: String) {
        if (Build.VERSION.SDK_INT >= 33) {
            activity.getSystemService(LocaleManager::class.java)?.applicationLocales =
                if (tag.isEmpty()) LocaleList.getEmptyLocaleList() else LocaleList.forLanguageTags(tag)
        } else {
            AppPrefs(activity).language = tag
            activity.recreate()
        }
    }

    /**
     * The activity's context: in the chosen language below Android 13 (from 13 on Android does that itself), and on a
     * tablet with the device's own smallest width, so that its texts say "device" in a narrow split-screen window too.
     * Only these two are set: a copy of the whole configuration would keep the window's size of this moment for good.
     */
    fun wrap(base: Context, deviceWidthDp: Int = deviceSmallestWidthDp(base)): Context {
        val tag = if (Build.VERSION.SDK_INT >= 33) "" else canonical(AppPrefs(base).language)
        val tablet = deviceWidthDp >= TABLET_DP
        if (tag.isEmpty() && !tablet) return base
        val change = Configuration().apply { fontScale = 0f }     // 0: not set, the system's text size stays
        if (tag.isNotEmpty()) change.setLocales(LocaleList(Locale.forLanguageTag(tag)))
        if (tablet) change.smallestScreenWidthDp = deviceWidthDp
        return base.createConfigurationContext(change)
    }

    /**
     * The tag of the app's language for a stored or given tag: "zh", "zh-Hans" and "zh-TW" are the app's "zh-CN" (it has
     * one Chinese), "de-AT" is "de", "" or a language the app does not have is "" (the phone's language). Only the exact
     * list tags were accepted before, so a stored "zh" was ignored and the phone's language was shown instead.
     */
    internal fun canonical(tag: String): String = if (tag.isEmpty()) "" else match(Locale.forLanguageTag(tag))

    /**
     * The app's language that a locale belongs to: by language, so "zh", "zh-Hans" and "zh-CN" are all the app's Chinese
     * (res/values-zh, simplified characters; a plain "zh" used to find no text with the old values-zh-rCN folder).
     * Traditional Chinese (zh-TW, zh-HK) is not translated yet: the app shows its simplified Chinese for it (below Android
     * 13, [canonical] and [wrap]); Android's own per-app language from 13 on does not give it the simplified texts.
     */
    internal fun match(locale: Locale): String =
        TAGS.firstOrNull { Locale.forLanguageTag(it).language == locale.language } ?: ""
}
