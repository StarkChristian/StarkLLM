package com.starkllm.app

import android.app.Application
import android.os.Build
import android.provider.Settings
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * The screen that was open, kept in the activity's saved state (MainActivity.onSaveInstanceState): when Android ends
 * the app in the background and the user comes back, that screen is open again, and a chat has what was typed in its
 * field (the field keeps its text itself, under the chat's nonce). Tablet test, 22 Dec 2026: the app came back on
 * Today and the question that was not sent yet was gone. Android keeps the saved state, the app writes no file for it;
 * it is gone when the user closes the app in the list of recent apps.
 */
internal class ScreenRestore {
    /** a model that is new: the activity's saved state is taken once, not again when the activity only turns */
    private var fresh = true

    /** The screen to open, or null: nothing was kept, the model was there already, or another PC is in use now */
    fun take(saved: String?, linkId: String?): Screen? {
        if (!fresh) return null
        fresh = false
        val kept = runCatching { JSON.decodeFromString(Kept.serializer(), saved ?: return null) }.getOrNull() ?: return null
        return kept.screen.takeIf { linkId != null && kept.link == linkId && it != Screen.Pair && it != Screen.Home }
    }

    @Serializable
    private data class Kept(val link: String, val screen: Screen)

    companion object {
        private val JSON = Json { ignoreUnknownKeys = true }

        fun save(screen: Screen, linkId: String?): String? =
            linkId?.let { runCatching { JSON.encodeToString(Kept.serializer(), Kept(it, screen)) }.getOrNull() }
    }
}

/** The name the PC lists this phone under: the one the user gave it, else maker and model */
internal fun deviceName(app: Application): String =
    Settings.Global.getString(app.contentResolver, "device_name")?.takeIf { it.isNotBlank() }
        ?: listOf(Build.MANUFACTURER.replaceFirstChar { it.uppercase() }, Build.MODEL).joinToString(" ")
