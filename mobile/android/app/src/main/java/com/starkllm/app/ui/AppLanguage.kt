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
        } else AppPrefs(context).language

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

    /** The context in the chosen language, below Android 13 (from 13 on Android does it) */
    fun wrap(base: Context): Context {
        if (Build.VERSION.SDK_INT >= 33) return base
        val tag = AppPrefs(base).language.takeIf { it in TAGS } ?: return base
        val config = Configuration(base.resources.configuration)
        config.setLocales(LocaleList(Locale.forLanguageTag(tag)))
        return base.createConfigurationContext(config)
    }

    /**
     * The app's language that a locale belongs to: by language, so "zh", "zh-Hans" and "zh-CN" are all the app's Chinese
     * (res/values-zh, simplified characters; a plain "zh" used to find no text with the old values-zh-rCN folder).
     * Traditional Chinese (zh-TW, zh-HK) is not translated yet: Android shows English for it.
     */
    internal fun match(locale: Locale): String =
        TAGS.firstOrNull { Locale.forLanguageTag(it).language == locale.language } ?: ""
}
