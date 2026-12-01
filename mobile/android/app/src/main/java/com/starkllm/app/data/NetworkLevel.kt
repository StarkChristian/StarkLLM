package com.starkllm.app.data

/**
 * The connection level of the PC (desktop/netlevel.js), from open to closed. Not what this phone may do there
 * (Hello.level: ask, work, manage). Only the PC says it, in an answer over the pinned connection; a phone cannot tell
 * CONFIDENTIAL from a PC that is off, so the app never concludes it from silence.
 */
enum class NetworkLevel(val id: String) {
    CONNECTED("connected"),
    HOME("home"),
    CONFIDENTIAL("confidential");

    companion object {
        /** null: an older PC, or a level this app does not know; then nothing is claimed */
        fun of(id: String?): NetworkLevel? = entries.firstOrNull { it.id == id }
    }
}

/** The level the PC said last, and when (the phone's clock) */
data class KnownLevel(val level: NetworkLevel, val at: Long)

/** What a phone may do on a PC; anything else is no role (an early PC sent its connection level in that place) */
val ROLES = setOf("ask", "work", "manage")
