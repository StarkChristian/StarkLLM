package com.starkllm.app.data

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.os.Build
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.text.Normalizer
import java.util.Locale

/**
 * "Help with this phone" (docs/phone-helper.md): a fixed list of things people ask about their phone. For each one the
 * app has a title, a sentence about what to do, keywords in the app's ten languages (assets/helper) and, here, the
 * pages of the Android settings to try. The PC's local model, or the keyword search on the phone, only chooses an id
 * of this list: no intent, address or package name ever comes from a model or from the PC.
 */
data class Open(val action: String, val minSdk: Int = 0, val maker: String? = null)

data class HelpText(val id: String, val title: String, val hint: String, val keywords: List<String>)

object HelperCatalog {
    const val NONE = "none"
    const val SCAM = "scam"
    val LANGUAGES = listOf("en", "de", "es", "fr", "it", "tr", "ar", "fa", "zh", "ja")

    private const val S = "android.settings."
    private const val PANEL = "android.settings.panel.action."
    private const val POWER = "android.intent.action.POWER_USAGE_SUMMARY"

    /** id -> the settings pages to try, in order (newer Android first, then the page every phone has). An empty list: words only. */
    val OPENS: Map<String, List<Open>> = linkedMapOf(
        "text-size" to listOf(Open(S + "TEXT_READING_SETTINGS", minSdk = 33), Open(S + "DISPLAY_SETTINGS")),
        "brightness" to listOf(Open(S + "DISPLAY_SETTINGS")),
        "dark-mode" to listOf(Open(S + "DARK_THEME_SETTINGS", minSdk = 30), Open(S + "DISPLAY_SETTINGS")),
        "screen-timeout" to listOf(Open(S + "DISPLAY_SETTINGS")),
        "auto-rotate" to listOf(Open(S + "AUTO_ROTATE_SETTINGS", minSdk = 31), Open(S + "DISPLAY_SETTINGS")),
        "night-light" to listOf(Open(S + "NIGHT_DISPLAY_SETTINGS"), Open(S + "DISPLAY_SETTINGS")),
        "wifi" to listOf(Open(S + "WIFI_SETTINGS")),
        "no-internet" to listOf(Open(PANEL + "INTERNET_CONNECTIVITY", minSdk = 29), Open(S + "WIRELESS_SETTINGS")),
        "mobile-data" to listOf(Open(S + "NETWORK_OPERATOR_SETTINGS"), Open(S + "DATA_ROAMING_SETTINGS"), Open(S + "WIRELESS_SETTINGS")),
        "roaming" to listOf(Open(S + "DATA_ROAMING_SETTINGS"), Open(S + "NETWORK_OPERATOR_SETTINGS")),
        "airplane" to listOf(Open(S + "AIRPLANE_MODE_SETTINGS"), Open(S + "WIRELESS_SETTINGS")),
        "bluetooth" to listOf(Open(S + "BLUETOOTH_SETTINGS")),
        "hotspot" to listOf(Open(S + "TETHER_SETTINGS"), Open(S + "WIRELESS_SETTINGS")),
        "data-usage" to listOf(Open(S + "DATA_USAGE_SETTINGS"), Open(S + "WIRELESS_SETTINGS")),
        "nfc" to listOf(Open(S + "NFC_SETTINGS"), Open(S + "WIRELESS_SETTINGS")),
        "sim-network" to listOf(Open(S + "NETWORK_OPERATOR_SETTINGS"), Open(S + "WIRELESS_SETTINGS")),
        "cast" to listOf(Open(S + "CAST_SETTINGS"), Open(S + "DISPLAY_SETTINGS")),
        "volume" to listOf(Open(PANEL + "VOLUME", minSdk = 29), Open(S + "SOUND_SETTINGS")),
        "ringtone" to listOf(Open(S + "SOUND_SETTINGS")),
        "do-not-disturb" to listOf(Open(S + "ZEN_MODE_SETTINGS"), Open(S + "ZEN_MODE_PRIORITY_SETTINGS"), Open(S + "SOUND_SETTINGS")),
        "vibration" to listOf(Open(S + "SOUND_SETTINGS")),
        "notifications" to listOf(Open(S + "ALL_APPS_NOTIFICATION_SETTINGS", minSdk = 33), Open(S + "NOTIFICATION_SETTINGS"), Open(S + "APPLICATION_SETTINGS")),
        "storage" to listOf(Open(S + "INTERNAL_STORAGE_SETTINGS"), Open("android.os.storage.action.MANAGE_STORAGE")),
        "battery" to listOf(Open("com.samsung.android.sm.ACTION_BATTERY", maker = "samsung"), Open(POWER), Open(S + "BATTERY_SAVER_SETTINGS")),
        "battery-saver" to listOf(Open(S + "BATTERY_SAVER_SETTINGS"), Open(POWER)),
        "background-apps" to listOf(Open(S + "IGNORE_BATTERY_OPTIMIZATION_SETTINGS"), Open(S + "BATTERY_SAVER_SETTINGS")),
        "apps" to listOf(Open(S + "MANAGE_APPLICATIONS_SETTINGS"), Open(S + "APPLICATION_SETTINGS")),
        "default-apps" to listOf(Open(S + "MANAGE_DEFAULT_APPS_SETTINGS"), Open(S + "APPLICATION_SETTINGS")),
        "app-permissions" to listOf(Open(S + "PRIVACY_SETTINGS", minSdk = 29), Open(S + "APPLICATION_SETTINGS")),
        "date-time" to listOf(Open(S + "DATE_SETTINGS")),
        "language" to listOf(Open(S + "LOCALE_SETTINGS")),
        "keyboard" to listOf(Open(S + "INPUT_METHOD_SETTINGS")),
        "location" to listOf(Open(S + "LOCATION_SOURCE_SETTINGS")),
        "update" to listOf(Open(S + "SYSTEM_UPDATE_SETTINGS"), Open(S + "DEVICE_INFO_SETTINGS")),
        "about-phone" to listOf(Open(S + "DEVICE_INFO_SETTINGS")),
        "captions" to listOf(Open(S + "CAPTIONING_SETTINGS")),
        "hearing-aids" to listOf(Open(S + "HEARING_DEVICES_SETTINGS", minSdk = 34), Open(S + "BLUETOOTH_SETTINGS")),
        // words only: the app opens no page for a PIN or a password, and these have no settings page
        "screen-lock" to emptyList(),
        "restart" to emptyList(),
        "screenshot" to emptyList(),
        "flashlight" to emptyList(),
        "talkback-off" to emptyList(),
    )

    /**
     * Pages the helper never opens, whatever the list says: installing unknown apps, developer options, device
     * administrators, accessibility and overlay grants, special access of other apps, accounts, passwords and screen
     * locks, payment. Checked again right before a page is opened.
     */
    private val NEVER = Regex(
        "UNKNOWN_APP|INSTALL|DEVELOPMENT|DEVICE_ADMIN|DEVICE_POLICY|ADD_DEVICE|ACCESSIBILITY|OVERLAY|ACCOUNT|SYNC|PASSWORD|CREDENTIAL|SECURITY|" +
            "BIOMETRIC|FINGERPRINT|FACE_|LOCK|PAYMENT|AUTOFILL|NOTIFICATION_LISTENER|NOTIFICATION_POLICY_ACCESS|USAGE_ACCESS|WRITE_SETTINGS|" +
            "ALL_FILES|VPN|PRIVATE_DNS|WEBVIEW|ROLE|DETAILS|ENROLL",
        RegexOption.IGNORE_CASE,
    )
    private val SHAPE = Regex("^(android\\.settings\\.[A-Za-z_.]{3,60}|android\\.intent\\.action\\.POWER_USAGE_SUMMARY|android\\.os\\.storage\\.action\\.MANAGE_STORAGE|com\\.samsung\\.android\\.sm\\.ACTION_BATTERY)$")

    fun mayOpen(action: String): Boolean = SHAPE.matches(action) && !NEVER.containsMatchIn(action)

    fun knows(id: String): Boolean = id in OPENS

    /** the pages to try on this phone, in order */
    fun candidates(id: String, sdk: Int = Build.VERSION.SDK_INT, maker: String = Build.MANUFACTURER.orEmpty()): List<String> =
        OPENS[id].orEmpty().filter { sdk >= it.minSdk && (it.maker == null || maker.lowercase(Locale.ROOT).contains(it.maker)) && mayOpen(it.action) }.map { it.action }

    /** one language's texts: lines of id|title|hint|keyword,keyword */
    fun parse(tsv: String): List<HelpText> = tsv.lineSequence().filter { it.isNotBlank() }.mapNotNull { line ->
        val p = line.split('|')
        if (p.size != 4 || !knows(p[0])) null else HelpText(p[0], p[1], p[2], p[3].split(',').map { it.trim() }.filter { it.isNotEmpty() })
    }.toList()

    /**
     * Opens the first of the task's pages that this phone has, with a plain intent: an action, no data, no extras, no
     * package. The action that opened, or null when the phone has none of them (then the words stay).
     */
    fun open(context: Context, id: String, sdk: Int = Build.VERSION.SDK_INT, maker: String = Build.MANUFACTURER.orEmpty()): String? {
        for (action in candidates(id, sdk, maker)) {
            try {
                context.startActivity(Intent(action).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                return action
            } catch (e: ActivityNotFoundException) {
                // this phone has no such page: the next one
            } catch (e: SecurityException) {
                // a maker closed the page to other apps: the next one
            }
        }
        return null
    }
}

/** Searching words in what people write: the same rules as normalize and hasWord in desktop/phone-helper.js */
object HelperWords {
    private val DROP = Regex("[\\u200b-\\u200f\\u2066-\\u2069\\u064b-\\u0652\\u0640\\u0307]")
    private val SPACES = Regex("\\s+")

    fun normalize(text: String): String =
        Normalizer.normalize(text, Normalizer.Form.NFKC).lowercase(Locale.ROOT).replace(DROP, "").replace(SPACES, " ").trim()

    private fun wordChar(c: Char?) = c != null && c.isLetterOrDigit()

    /** one of the terms is in the text; a Latin term starts at a word boundary and, without a * at its end, ends at one */
    fun hasWord(text: String, terms: List<String>): Boolean {
        val t = normalize(text)
        return terms.any { raw ->
            val open = raw.endsWith("*")
            val term = normalize(if (open) raw.dropLast(1) else raw)
            if (term.isEmpty()) return@any false
            val latin = term[0] in 'a'..'z' || term[0] in '0'..'9'
            var at = t.indexOf(term)
            while (at != -1) {
                if (!latin || (!wordChar(t.getOrNull(at - 1)) && (open || !wordChar(t.getOrNull(at + term.length))))) return@any true
                at = t.indexOf(term, at + 1)
            }
            false
        }
    }

    /** the lists of words.json: "scam", "sensitive" */
    fun lists(json: String): Map<String, List<String>> =
        (com.starkllm.app.data.json.parseToJsonElement(json) as JsonObject).filterValues { it is JsonArray }
            .mapValues { (_, v) -> (v as JsonArray).mapNotNull { (it as? JsonPrimitive)?.content } }
}

/** The texts of all languages, and the keyword search that works without a PC */
class HelperTexts(private val byLanguage: Map<String, List<HelpText>>) {
    fun text(id: String, language: String): HelpText? =
        (byLanguage[language] ?: byLanguage["en"])?.firstOrNull { it.id == id } ?: byLanguage["en"]?.firstOrNull { it.id == id }

    private fun noSpaces(c: Char): Boolean = when (Character.UnicodeScript.of(c.code)) {
        Character.UnicodeScript.HAN, Character.UnicodeScript.HIRAGANA, Character.UnicodeScript.KATAKANA -> true
        else -> false
    }

    /**
     * A keyword is found where a word starts (so endings may follow: "internetim"); a short one (up to three letters:
     * "sim", "tv") only as a whole word; Chinese and Japanese anywhere.
     */
    private fun found(text: String, keyword: String): Boolean {
        if (noSpaces(keyword[0])) return keyword in text
        var at = text.indexOf(keyword)
        while (at != -1) {
            val starts = at == 0 || !text[at - 1].isLetterOrDigit()
            val ends = keyword.length > 3 || text.getOrNull(at + keyword.length)?.isLetterOrDigit() != true
            if (starts && ends) return true
            at = text.indexOf(keyword, at + 1)
        }
        return false
    }

    /**
     * The entries whose keywords are in the sentence, in any of the ten languages, best first (longer and more
     * keywords count more), at most [limit].
     */
    fun search(query: String, limit: Int = 3): List<String> {
        val q = HelperWords.normalize(query)
        if (q.isEmpty()) return emptyList()
        val hits = mutableMapOf<String, MutableSet<String>>()
        for (list in byLanguage.values) for (t in list) for (k in t.keywords) {
            val kn = HelperWords.normalize(k)
            if (kn.isNotEmpty() && found(q, kn)) hits.getOrPut(t.id) { mutableSetOf() }.add(kn)
        }
        val order = HelperCatalog.OPENS.keys.toList()
        return hits.entries.sortedWith(compareBy({ -it.value.sumOf { k -> k.length } }, { order.indexOf(it.key) })).take(limit).map { it.key }
    }
}

/** What the app loads once from its assets */
class Helper(val texts: HelperTexts, private val words: Map<String, List<String>>) {
    /** somebody else asks for remote access, a code, gift cards, money: the warning, and nothing is opened */
    fun soundsLikeScam(text: String): Boolean = HelperWords.hasWord(text, words["scam"].orEmpty())

    /** words of screens the helper does not look at: passwords, codes, banking, payment */
    fun sensitive(text: String): Boolean = HelperWords.hasWord(text, words["sensitive"].orEmpty())

    companion object {
        @Volatile private var loaded: Helper? = null

        /** the app's language as the files are named */
        fun language(locale: Locale = Locale.getDefault()): String = locale.language.takeIf { it in HelperCatalog.LANGUAGES } ?: "en"

        fun of(context: Context): Helper = loaded ?: synchronized(this) {
            loaded ?: run {
                val assets = context.applicationContext.assets
                fun read(name: String) = assets.open("helper/$name").bufferedReader(Charsets.UTF_8).use { it.readText() }
                Helper(HelperTexts(HelperCatalog.LANGUAGES.associateWith { HelperCatalog.parse(read("$it.tsv")) }), HelperWords.lists(read("words.json"))).also { loaded = it }
            }
        }
    }
}
