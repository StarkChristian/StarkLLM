package com.starkllm.app.ui

import android.app.Activity
import android.app.LocaleManager
import android.content.Context
import android.content.res.Configuration
import android.os.Build
import android.os.LocaleList
import android.text.TextUtils
import android.view.View
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection
import com.starkllm.app.data.AppPrefs
import java.util.Locale

/**
 * The app's language, chosen in Settings, independent of the phone's. From Android 13 on Android keeps the choice (per-app
 * language, res/xml/locales_config.xml; it is also in the system's App languages screen); below, the app keeps it and
 * wraps the activity's context with it (MainActivity.attachBaseContext).
 */
object AppLanguage {
    /** The app's languages by total number of speakers, largest first (owner, 2 Dec; as in locales_config.xml) */
    val TAGS = listOf("en", "zh-CN", "hi", "es", "ar", "fr", "pt", "ru", "id", "de", "ja", "tr", "fa", "it", "uk")

    /** Each language in its own name, so it can be found whatever the app's language is now */
    val NAMES = mapOf(
        "en" to "English", "zh-CN" to "\u4e2d\u6587", "hi" to "\u0939\u093f\u0928\u094d\u0926\u0940", "es" to "Español", "ar" to "\u0627\u0644\u0639\u0631\u0628\u064a\u0629",
        "fr" to "Français", "pt" to "Português", "ru" to "\u0420\u0443\u0441\u0441\u043a\u0438\u0439", "id" to "Bahasa Indonesia", "de" to "Deutsch", "ja" to "\u65e5\u672c\u8a9e", "tr" to "Türkçe", "uk" to "\u0423\u043a\u0440\u0430\u0457\u043d\u0441\u044c\u043a\u0430",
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
            // what is shown outside the app (widget, the name of the reminders) is written again in the new language
            runCatching { com.starkllm.app.widget.DeadlinesWidget.update(activity.applicationContext) }
            runCatching {
                val known = activity.getSystemService(android.app.NotificationManager::class.java).getNotificationChannel(com.starkllm.app.reminders.Reminders.CHANNEL)
                if (known != null) com.starkllm.app.reminders.Reminders.channel(activity.applicationContext)
            }
            activity.recreate()
        }
    }

    /**
     * Is the language of [context] written right to left? By its language, not by the layout direction Android keeps
     * for the window: on Android 12 (tablet test, 22 Dec 2026) the window kept the direction of the language before
     * when the language was changed in the app, so Persian stood left to right and German was mirrored after Arabic,
     * until the app was started again.
     */
    fun rtl(context: Context): Boolean =
        TextUtils.getLayoutDirectionFromLocale(context.resources.configuration.locales[0]) == View.LAYOUT_DIRECTION_RTL

    /** The window of [activity] gets the direction of the app's language ([rtl]); called when the activity is created */
    fun direct(activity: Activity) {
        activity.window.decorView.layoutDirection = if (rtl(activity)) View.LAYOUT_DIRECTION_RTL else View.LAYOUT_DIRECTION_LTR
    }

    /**
     * The context in the chosen language, below Android 13 (from 13 on Android does it). For the activity, and for all
     * that writes text outside it: reminders, the widget, the tile and the notice of a running answer have the
     * system's context, so they were in the phone's language while the app was in another one.
     */
    fun wrap(base: Context): Context {
        if (Build.VERSION.SDK_INT >= 33) return base
        val tag = canonical(AppPrefs(base).language).takeIf { it.isNotEmpty() } ?: return base
        val config = Configuration(base.resources.configuration)
        val locale = Locale.forLanguageTag(tag)
        config.setLocales(LocaleList(locale))
        config.setLayoutDirection(locale)
        return base.createConfigurationContext(config)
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

/**
 * Everything inside is laid out in the direction of the app's language ([AppLanguage.rtl]), whatever direction the
 * window has kept: the screens, and the dialogs and sheets opened from them.
 */
@Composable
fun LanguageDirection(content: @Composable () -> Unit) {
    val context = LocalContext.current
    val locale = LocalConfiguration.current.locales[0]
    val direction = remember(context, locale) { if (AppLanguage.rtl(context)) LayoutDirection.Rtl else LayoutDirection.Ltr }
    CompositionLocalProvider(LocalLayoutDirection provides direction, content = content)
}
