package com.starkllm.app.data

/**
 * The relay ids of one pairing (docs/phone-away.md): the one the phone opens the relay with, and the one before it.
 * Phones paired before 2.10 share their PC's older id. The PC gives each of them an id of its own and names it in hello
 * (`relay_id`) once the relay has it. The rules and their cases are shared with the PC and the iPhone app
 * (desktop/test/fixtures/relay-id-move.json, read by RelayIdsTest):
 * - the phone opens the relay with its own id, and with the one before it once, only when the relay does not know its
 *   own (404);
 * - the move ends with the PC's first answer 200 on the own id, or with its 403 "wrong-device" on the one before.
 * onChange: the ids to keep (LinkStore.relayIds).
 */
class RelayIds(
    current: String,
    before: String? = null,
    private val onChange: (String, String?) -> Unit = { _, _ -> },
) {
    @Volatile var current: String = current
        private set
    @Volatile var before: String? = before?.takeIf { it != current }
        private set

    /** the ids to open the relay with, in this order; the second only after a 404 on the first */
    @Synchronized
    fun list(): List<String> = listOfNotNull(current, before)

    /** hello named this phone's own id: true when it is a new one (the id in use is kept as the one before it) */
    @Synchronized
    fun moveTo(id: String?): Boolean {
        if (id == null || id == current || id == before || !Relay.ID.matches(id)) return false
        before = before ?: current
        current = id
        onChange(id, before)
        return true
    }

    /** the PC answered with [status] over a relay connection opened with [id]; wrongDevice: its 403 said "wrong-device" */
    @Synchronized
    fun answered(id: String, status: Int, wrongDevice: Boolean) {
        val old = before ?: return
        val over = (id == current && status == 200) || (id == old && status == 403 && wrongDevice)
        if (!over) return
        before = null
        onChange(current, null)
    }
}

/**
 * hello for a pairing without a relay (the computer's pairing code named none): relay_url together with a valid
 * relay_id gives both, the address only when it passes [Relay.validUrl]. A pairing that has a relay keeps its address
 * whatever relay_url says (desktop/test/fixtures/relay-id-move.json). The address and the id to take, or null.
 */
internal fun relayToTake(pairedRelayUrl: String?, hello: Hello): Pair<String, String>? {
    if (pairedRelayUrl != null) return null
    val url = hello.relayUrl ?: return null
    val id = hello.relayId ?: return null
    return (url to id).takeIf { Relay.validUrl(url) && Relay.ID.matches(id) }
}
