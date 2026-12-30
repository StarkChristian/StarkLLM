package com.starkllm.app.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement

val json = Json { ignoreUnknownKeys = true; explicitNulls = false; coerceInputValues = true }

@Serializable
data class PairRequest(
    val code: String,
    val name: String,
    // the earlier pairing of this phone with the same PC: the PC replaces it instead of listing the phone twice
    val replaces: String? = null,
    @SerialName("replaces_token") val replacesToken: String? = null,
    // new for each try; the phone and the computer both show the six digits made from it (PairMatch) before "Allow"
    val nonce: String? = null,
)

@Serializable
data class PairResponse(
    @SerialName("device_id") val deviceId: String,
    val token: String,
    @SerialName("pc_name") val pcName: String = "",
    val version: String = "",
    val level: String = "work",
)

@Serializable
data class Hello(
    @SerialName("pc_name") val pcName: String = "",
    val version: String = "",
    @SerialName("device_id") val deviceId: String = "",
    @SerialName("signed_in") val signedIn: Boolean = false,
    /** what this phone may do, set on the PC (Settings > Phone): ask, work or manage; older PCs send none (= work) */
    val level: String = "work",
    /** this answer came through the StarkLLM relay: the phone is away from home (2.6) */
    @SerialName("via_relay") val viaRelay: Boolean = false,
    /** the way this answer came: "home", "direct" or "relay" (2.7; older PCs send only via_relay) */
    val via: String = "",
    /** what this PC does for a phone beyond the basics (FEATURE_...); a PC that sends none offers none of it */
    val features: List<String> = emptyList(),
    /** the PC's next certificate fingerprint, during a renewal (PinRollover); none: no renewal under way */
    @SerialName("next_pin") val nextPin: String? = null,
    /** the day the PC switches at the latest (YYYY-MM-DD): information only, the phone never decides by its own clock */
    @SerialName("pin_switch") val pinSwitch: String? = null,
    /** this phone's own relay id, while it moves to it from the PC's shared one of older pairings (RelayIds.kt, 2.10) */
    // read as it comes: a number or a list there is ignored, not a reason to fail the whole hello (relay-id-move.json)
    @SerialName("relay_id") private val relayIdSent: JsonElement? = null,
    /** the relay's address, named with relay_id for a phone paired without a relay (RelayIds.kt relayToTake, 2.11) */
    @SerialName("relay_url") private val relayUrlSent: JsonElement? = null,
) {
    val relayId: String? get() = (relayIdSent as? kotlinx.serialization.json.JsonPrimitive)?.takeIf { it.isString }?.content
    val relayUrl: String? get() = (relayUrlSent as? kotlinx.serialization.json.JsonPrimitive)?.takeIf { it.isString }?.content
}

/** the PC searches the web for a question of this phone ("use_web_search" is not dropped by its phone link) */
const val FEATURE_WEB_SEARCH = "web_search"

/** the PC keeps reports of answers (PUT/DELETE /api/v1/chat/message/{id}/report): without it the phone offers no Report */
const val FEATURE_ANSWER_REPORTS = "answer_reports"

/** the way the last answer came, for the top bar ("Connected · away · direct") */
val Hello.route: Route
    get() = when {
        via == "direct" -> Route.DIRECT
        via == "relay" || viaRelay -> Route.RELAY
        else -> Route.HOME
    }

/** The PC's direct ways for this phone (POST /phone/v1/direct/offer, desktop/phone-direct.js) */
@Serializable
data class DirectOffer(
    @SerialName("key_id") val keyId: String,
    val key: String,
    @SerialName("expires_in") val expiresIn: Int = 900,
    /** the PC has an IPv6 address: the phone may try the IPv6 way */
    val ipv6: Boolean = false,
    /** a port on the PC's home router, when the user turned it on there */
    val mapped: DirectAddress? = null,
    /** the PC offers IPv4 through NAT over UDP (it has a STUN server): the phone may try the UDP way */
    val udp: Boolean = false,
)

/** POST /phone/v1/direct/udp: a session id, the key id of the offer and this phone's candidates (Udp.kt) */
@Serializable
data class UdpRequest(@SerialName("key_id") val keyId: String, val session: String, val candidates: List<DirectAddress>)

/** the PC's candidates for the UDP way */
@Serializable
data class UdpAnswer(val candidates: List<DirectAddress> = emptyList())

@Serializable
data class DirectAddress(val host: String, val port: Int)

@Serializable
data class PunchRequest(val address: String, val port: Int)

@Serializable
data class PunchAnswer(val host: String = "", val port: Int = 0)

@Serializable
data class Workspace(val id: Int, val name: String = "")

@Serializable
data class ChatSummary(
    val id: Int,
    val title: String = "",
    @SerialName("is_pinned") val pinned: Boolean = false,
    @SerialName("created_at") val createdAt: String = "",
)

/** A recent chat of any workspace, for the drawer */
data class RecentChat(val workspace: Workspace, val chat: ChatSummary)

@Serializable
data class Deadline(
    val key: String,
    val date: String,
    val kind: String = "deadline",
    val amount: String? = null,
    val sender: String? = null,
    val title: String? = null,
    val filename: String? = null,
    val text: String = "",
    val days: Int = 0,
    val state: String = "upcoming",          // overdue, today, soon, upcoming
    val done: Boolean = false,
    @SerialName("workspace_id") val workspaceId: Int? = null,
)

@Serializable
data class Deadlines(val today: String = "", val deadlines: List<Deadline> = emptyList())

@Serializable
data class RecentDocument(
    val id: Int,
    val filename: String = "",
    val workspace: String? = null,
    @SerialName("workspace_id") val workspaceId: Int? = null,
    val added: String? = null,
    /** what the PC read in the letter (dashboard.py, _describe_letter); none for a document that is not a letter */
    val sender: String? = null,
    @SerialName("letter_kind") val letterKind: String? = null,
    @SerialName("asked_amount") val askedAmount: String? = null,
    /** the amount the letter is about (its first due amount; dashboard.py, letter_amount); an older PC sends none */
    @SerialName("letter_amount") val letterAmount: String? = null,
    /** the PC found signs of a scam (document_checks.py, scam_signs): shown with a warning and without its amount */
    val suspicious: Boolean = false,
    /** the letter contains a hidden note to AI assistants, which the PC ignored (ai_instructions, hidden_text) */
    @SerialName("ai_note") val aiNote: Boolean = false,
)

@Serializable
data class Home(val today: String = "", val recent: List<RecentDocument> = emptyList())

@Serializable
data class InboxCount(@SerialName("new_count") val newCount: Int = 0)

@Serializable
data class ModelList(val models: List<String> = emptyList())

@Serializable
data class Transcription(
    val text: String = "",
    /** the fields below come from a PC that chooses among the user's languages; a PC from before sends only the text */
    val language: String? = null,
    /** the PC was not sure between two of the user's languages */
    val uncertain: Boolean = false,
    /** a language the user did not name on the PC, heard clearly */
    val outside: Boolean = false,
    val alternatives: List<String> = emptyList(),
    /** the recording in the PC's memory (two minutes): for "write it down in another language" */
    val id: String? = null,
    val empty: Boolean = false,
    /** why there is no text: "no_speech" or "unclear" */
    val reason: String? = null,
) {
    /** whether another language is offered above the question field: whenever the PC had more than one to choose from */
    val offersOther: Boolean get() = id != null && language != null && alternatives.isNotEmpty()
}

@Serializable
data class DictationAgain(val id: String, val language: String)

@Serializable
data class DictationDone(val id: String, val kept: Boolean)

/**
 * Whether a dictated text is still (mostly) in the question that is sent: only then its language counts as used on
 * the PC. Small corrections do not matter; a text that was deleted or rewritten does.
 */
fun dictationKept(question: String, dictated: String): Boolean {
    fun words(s: String) = s.lowercase().split(Regex("[\\s\\p{P}]+")).filter { it.isNotEmpty() }
    val said = words(dictated)
    if (said.isEmpty()) return false
    val sent = words(question).toSet()
    return said.count { it in sent } * 10 >= said.size * 6
}

/** The same recording written down again: the new text takes the place of the old one; typed text is never lost. */
fun replaceDictated(text: String, before: String, after: String): String {
    val old = before.trim()
    val at = if (old.isEmpty()) -1 else text.lastIndexOf(old)
    if (at < 0) return listOf(text.trim(), after.trim()).filter { it.isNotEmpty() }.joinToString(" ")
    return text.substring(0, at) + after.trim() + text.substring(at + old.length)
}

@Serializable
data class BackupInfo(
    val enabled: Boolean = false,
    val running: Boolean = false,
    val lastSuccess: Long? = null,
    val nextDue: Long? = null,
    val lastError: BackupError? = null,
)

@Serializable
data class BackupError(val code: String = "failed", val at: Long? = null)

@Serializable
data class ProtectionInfo(val enabled: Boolean = false, val passphrase: Boolean = false)

/** GET /phone/v1/status: the desktop app's view of the PC (no paths, keys or file names) */
@Serializable
data class PcStatus(
    @SerialName("pc_name") val pcName: String = "",
    val version: String = "",
    val level: String = "work",
    val actions: List<String> = emptyList(),
    val backup: BackupInfo? = null,
    val protection: ProtectionInfo? = null,
    val offline: Boolean = false,
)

/** GET dashboard/system-status: the engine's view (models, Ollama) */
@Serializable
data class EngineStatus(
    val ollama: Part = Part(),
    @SerialName("text_model") val textModel: Part = Part(),
) {
    @Serializable
    data class Part(val status: String = "unknown", val name: String? = null, val version: String? = null)
}

@Serializable
data class ActionResult(val ok: Boolean = false, val action: String = "")

@Serializable
data class DoneRequest(val key: String, val done: Boolean)

/** What the PC saw in a photo before it is sent (StarkApi.photoProblems) */
@Serializable
data class PhotoLook(val problems: List<String> = emptyList())

@Serializable
data class UploadResult(val id: Int = 0, val filename: String = "", val status: String = "") {
    /** null while the PC is still reading the document, else whether it could */
    val readable: Boolean? get() = when (status) {
        "indexed" -> true
        "failed", "missing" -> false
        else -> null
    }
}

/**
 * The models the phone offers: not embedding models (they only turn text into numbers for the search and cannot answer),
 * and not Ollama's cloud models, which run on Ollama's servers: a question from the phone would leave the home (as on
 * the PC, backend/app/core/netguard.py is_cloud_model).
 */
fun isChatModel(name: String) = !name.contains("embed", ignoreCase = true) && !isCloudModel(name)

/** The same rule as is_cloud_model in backend/app/core/netguard.py: "gpt-oss:120b-cloud", "kimi-k2:1t-cloud", "x:cloud" */
fun isCloudModel(name: String): Boolean {
    val n = name.lowercase()
    return n.isNotEmpty() && (n.endsWith(":cloud") || n.endsWith("-cloud") || ":cloud" in n.substringAfterLast('/') || "-cloud" in n.substringAfterLast(':'))
}

@Serializable
data class NewChat(val id: Int, val title: String = "")

@Serializable
data class SessionMessage(
    val id: Int? = null,
    val role: String,
    val content: String = "",
    val sources: JsonElement? = null,
    /** "generating", "stopped", "error", "incomplete"; a whole answer has none (or "complete"); older PCs send none */
    val status: String? = null,
    /** the user reported this answer (AnswerReports.kt): {"reason": ..., "note": ...}; older PCs send none */
    val report: JsonElement? = null,
) {
    val reported: Boolean get() = report is kotlinx.serialization.json.JsonObject
    /** the reason and note given, to start the report sheet with them */
    val reportGiven: AnswerReport? get() = (report as? kotlinx.serialization.json.JsonObject)
        ?.let { runCatching { json.decodeFromJsonElement(AnswerReport.serializer(), it) }.getOrNull() }
}

/** A report of an answer, kept on the PC with the answer (PUT /api/v1/chat/message/{id}/report) */
@Serializable
data class AnswerReport(val reason: String, val note: String? = null)

@Serializable
data class Session(
    @SerialName("chat_id") val chatId: Int,
    val title: String = "",
    val messages: List<SessionMessage> = emptyList(),
)

@Serializable
data class ChatRequest(
    @SerialName("workspace_id") val workspaceId: Int,
    @SerialName("chat_id") val chatId: Int? = null,
    val message: String,
    val stream: Boolean = true,
    val language: String? = null,
    val model: String? = null,
    @SerialName("use_knowledge_base") val useKnowledgeBase: Boolean = false,
    /** the PC also searches the web; it ignores this while it is offline (backend chat.py) */
    @SerialName("use_web_search") val useWebSearch: Boolean = false,
    /** made up for this question; POST chat/stop with it stops its answer (a PC up to 2.8.3 drops it) */
    @SerialName("request_id") val requestId: String? = null,
    /** documents attached in this chat since its last answer (FreshUploads); left out when there are none */
    @SerialName("fresh_document_ids") val freshDocumentIds: List<Int>? = null,
)

/** Letters, digits and dashes, at most 36: the PC takes nothing else (desktop/phonelink.js, REQUEST_ID) */
fun newRequestId(): String = java.util.UUID.randomUUID().toString()

/** What the PC saves for an answer that was stopped before its first word; the app has its own words for that */
const val STOPPED_MARK = "*[Generation stopped]*"

/** One line of the chat as the phone shows it */
data class ChatLine(
    val role: String,
    val text: String,
    val sources: AnswerSources = AnswerSources.NONE,
    val streaming: Boolean = false,
    val failed: Boolean = false,
    /** the question went to the PC, but the connection broke before the answer was in: the answer is fetched later */
    val waiting: Boolean = false,
    /** the PC's state of this answer: "generating", "stopped", "error", "incomplete"; null or "complete": whole */
    val status: String? = null,
    /** the PC's number of this message: known once the chat was read from the PC (an answer can then be reported) */
    val id: Int? = null,
    /** the user reported this answer; the mark is kept on the PC */
    val reported: Boolean = false,
    /** the reason and note of that report, as the PC keeps them */
    val report: AnswerReport? = null,
)
