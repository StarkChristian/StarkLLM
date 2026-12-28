package com.starkllm.app.data

import android.content.Context
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer

/**
 * A paired PC. The token is the phone's key to it. [fingerprint] is the pin: the PC's certificate fingerprint now;
 * [nextPin] its next one during a renewal (PinRollover). The id never changes: the fingerprint at pairing (links made
 * before it was kept apart: their fingerprint), so the token, waiting questions and settings stay under it.
 */
data class Link(
    val pcName: String,
    val addresses: List<String>,
    val port: Int,
    val fingerprint: String,
    val deviceId: String,
    val token: String,
    val relayUrl: String? = null,
    val relayId: String? = null,
    /** the PC's shared relay id this phone had before its own one (RelayIds.kt): asked when the relay does not know the own one */
    val relayIdBefore: String? = null,
    val nextPin: String? = null,
    private val linkId: String? = null,
) {
    val id: String get() = linkId ?: fingerprint
}

@Serializable
private data class StoredLink(
    val pcName: String,
    val addresses: List<String>,
    val port: Int,
    val fingerprint: String,
    val deviceId: String,
    val token: String,      // AES-GCM cipher text (base64)
    val iv: String,
    val relayUrl: String? = null,
    val relayId: String? = null,
    val relayIdBefore: String? = null,
    val id: String? = null,       // none: the id is the fingerprint (also links written before they had an id of their own)
    val nextPin: String? = null,
) {
    val linkId: String get() = id ?: fingerprint
}

/**
 * Keeps the paired PCs on this phone (home, office, ...). Every device token is encrypted with an AES key that lives in
 * the Android Keystore and cannot be taken out of it (KeystoreBox); the app has no backup (AndroidManifest.xml), so a
 * token never leaves the phone.
 */
class LinkStore(context: Context) {
    private val prefs = context.getSharedPreferences("link", Context.MODE_PRIVATE)
    private val listSerializer = ListSerializer(StoredLink.serializer())
    private val box: Box = KeystoreBox(KEY_ALIAS)

    init {
        migrateSingleLink()
    }

    fun all(): List<Link> = stored().mapNotNull { s ->
        runCatching { Link(s.pcName, s.addresses, s.port, s.fingerprint, s.deviceId, decrypt(s.token, s.iv), s.relayUrl, s.relayId, s.relayIdBefore, s.nextPin, s.id) }.getOrNull()
    }

    /** the PC in use; the first one when none was chosen */
    fun current(): Link? {
        val links = all()
        val id = prefs.getString("current", null)
        return links.firstOrNull { it.id == id } ?: links.firstOrNull()
    }

    /** adds a PC or replaces the pairing with the same PC, and makes it the current one */
    fun save(link: Link) {
        val (cipherText, iv) = encrypt(link.token)
        val entry = StoredLink(link.pcName, link.addresses, link.port, link.fingerprint, link.deviceId, cipherText, iv, link.relayUrl, link.relayId,
            link.relayIdBefore, link.id.takeIf { it != link.fingerprint }, link.nextPin)
        write(stored().filter { it.linkId != link.id } + entry)
        prefs.edit().putString("current", link.id).commit()
    }

    fun select(id: String) {
        prefs.edit().putString("current", id).commit()
    }

    /** the address that answered last goes first next time */
    fun preferAddress(id: String, address: String) {
        val list = stored()
        val s = list.firstOrNull { it.linkId == id } ?: return
        if (s.addresses.firstOrNull() == address || address !in s.addresses) return
        write(list.map { if (it.linkId == id) it.copy(addresses = listOf(address) + (it.addresses - address)) else it })
    }

    /** after a hello changed them (PinRollover): the link keeps its id, token and place in the list */
    fun updatePins(id: String, pins: Pins) {
        val list = stored()
        if (list.none { it.linkId == id }) return
        write(list.map { if (it.linkId == id) it.copy(fingerprint = pins.pin, nextPin = pins.nextPin, id = id.takeIf { it != pins.pin }) else it })
    }

    /**
     * the relay of a pairing changed (RelayIds.kt): its address (named in hello for a pairing that had none), its own
     * id, and the shared one before it while still needed
     */
    fun relayIds(id: String, url: String, current: String, before: String?) {
        val list = stored()
        if (list.none { it.linkId == id }) return
        write(list.map { if (it.linkId == id) it.copy(relayUrl = url, relayId = current, relayIdBefore = before) else it })
    }

    fun remove(id: String) {
        val rest = stored().filter { it.linkId != id }
        write(rest)
        if (prefs.getString("current", null) == id) prefs.edit().remove("current").commit()
        if (rest.isEmpty()) box.destroy()
    }

    private fun stored(): List<StoredLink> =
        prefs.getString("links", null)?.let { runCatching { json.decodeFromString(listSerializer, it) }.getOrNull() }.orEmpty()

    private fun write(list: List<StoredLink>) {
        prefs.edit().putString("links", json.encodeToString(listSerializer, list)).commit()
    }

    // the first version kept one PC in separate keys
    private fun migrateSingleLink() {
        val token = prefs.getString("token", null) ?: return
        val iv = prefs.getString("iv", null)
        val fp = prefs.getString("fingerprint", null)
        if (iv != null && fp != null && stored().none { it.fingerprint == fp }) {
            write(stored() + StoredLink(
                prefs.getString("pcName", "PC").orEmpty(),
                prefs.getString("addresses", "").orEmpty().split(',').filter { it.isNotBlank() },
                prefs.getInt("port", 0), fp, prefs.getString("deviceId", "").orEmpty(), token, iv,
            ))
            prefs.edit().putString("current", fp).commit()
        }
        prefs.edit().remove("token").remove("iv").remove("fingerprint").remove("pcName").remove("addresses").remove("port").remove("deviceId").commit()
    }

    private fun encrypt(plain: String): Pair<String, String> = box.seal(plain)

    private fun decrypt(cipherText: String, iv: String): String = box.open(cipherText, iv)

    private companion object {
        const val KEY_ALIAS = "starkllm_link"
    }
}
