package com.starkllm.app.data

import java.io.IOException

// Why a request to the computer failed, as StarkApi tells it to the screens

/**
 * Why a request failed, in words the screens can show (strings.xml). removesPairing: the phone forgets the PC. Only the
 * paired PC itself can say that, over the pinned connection with the phone's token ("not-paired"); a device with
 * another certificate (WRONG_PC) cannot, or anyone in the Wi-Fi could unpair the phone.
 */
enum class Problem(val removesPairing: Boolean = false) {
    UNREACHABLE, WRONG_PC, CODE_CLOSED, WRONG_CODE, TOO_MANY_DEVICES, UNPAIRED(removesPairing = true), PC_OFFLINE, NOT_SIGNED_IN, NOT_ALLOWED, AWAY_OFF, PAIR_AT_HOME, UNREACHABLE_AWAY, SERVER,
    /**
     * The connection broke after the request had (at least partly) gone to the PC: a question, an upload. It is never
     * sent a second time (the PC may have it and finishes a question on its own); the app looks again later.
     */
    SENT,
    /** the PC took a read and then said nothing for too long, twice: it is there, and busy. What is shown stays. */
    NO_ANSWER,
    /** the file could not be read on the phone, and: because the phone's storage is full */
    FILE_UNREADABLE, NO_SPACE,
    /** more than the PC takes (100 MB) */
    TOO_LARGE,
    /** the PC is there and refused for now: its engine is still starting or stopped */
    NOT_READY,
    /** the PC is there and does not take this device for about 10 minutes: too many wrong tries came from it (429) */
    TOO_MANY_TRIES,
    /** StarkLLM on the PC is locked (Windows Hello / Touch ID): it answers again once it is unlocked there */
    PC_LOCKED,
    /** pairing: refused on the computer; nobody clicked "Allow" there in time; another phone is being paired right now */
    PAIR_REFUSED, PAIR_TIMEOUT, PAIR_BUSY;

    /** a question for a PC like this is kept on the phone when it is asked */
    val keepsForLater: Boolean get() = this == UNREACHABLE || this == UNREACHABLE_AWAY || this == PC_OFFLINE

    /**
     * a question that waits already goes on waiting: the PC does not have it, and this passes (its engine is starting,
     * nobody is signed in there, the phone is in another Wi-Fi where something else has the PC's address)
     */
    val staysWaiting: Boolean get() = keepsForLater || this == NOT_READY || this == TOO_MANY_TRIES || this == NOT_SIGNED_IN || this == WRONG_PC || this == AWAY_OFF || this == PC_LOCKED
}

/** How often the PC was silent while it answered one read: it is asked twice */
internal class Silence {
    private var times = 0
    fun again(): Boolean = ++times < 2
}

/** what became of a report of an answer (StarkApi.reportAnswer) */
enum class Reported { DONE, PC_CANNOT, GONE }

class ApiException(val problem: Problem, val detail: String = "", val why: AwayWhy? = null) : IOException("$problem $detail")

/**
 * Why the way away from home did not reach the PC, where the relay's answer tells it (item 18 of the stability list):
 * the top bar says it next to "Not reachable". null: not known (nothing answered in time).
 */
enum class AwayWhy { PC_NOT_ONLINE, NO_INTERNET, RELAY_DOWN }

/** what the relay's own failure says (RelaySocket.connect): 404 or 4504 the PC, a name not found the phone's internet */
internal fun awayWhy(e: Throwable?): AwayWhy? {
    val chain = generateSequence(e) { it.cause }.take(8).toList()
    val closed = chain.filterIsInstance<RelayClosedException>().firstOrNull()
    return when {
        chain.isEmpty() -> null
        closed != null && (closed.status == 404 || closed.status == RELAY_PC_DID_NOT_OPEN) -> AwayWhy.PC_NOT_ONLINE
        closed != null && closed.status >= 500 -> AwayWhy.RELAY_DOWN
        chain.any { it is java.net.UnknownHostException } -> AwayWhy.NO_INTERNET
        chain.any { it is java.net.ConnectException || it is java.net.NoRouteToHostException } -> AwayWhy.RELAY_DOWN
        else -> null
    }
}
