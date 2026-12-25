package com.starkllm.app.data

/**
 * The relay ids of one pairing (docs/phone-away.md): the one the phone opens the relay with, and the one before it.
 * Phones paired before 2.10 share their PC's older id. The PC gives each of them an id of its own and names it in hello
 * (`relay_id`) once the relay has it; from then on the phone opens the relay with its own id, and with the shared one
 * only when the relay does not know its own (404). The first connection on its own id ends the move, and the shared id
 * is forgotten. onChange: the ids to keep (LinkStore.relayIds).
 */
class RelayIds(current: String, before: String? = null, private val onChange: (String, String?) -> Unit = { _, _ -> }) {
    @Volatile var current: String = current
        private set
    @Volatile var before: String? = before?.takeIf { it != current }
        private set

    /** the ids to open the relay with, in this order */
    fun list(): List<String> = listOfNotNull(current, before)

    /** hello named this phone's own id: true when it is a new one (the id in use is kept as the one before it) */
    @Synchronized
    fun moveTo(id: String?): Boolean {
        if (id == null || id == current || !Relay.ID.matches(id)) return false
        before = before ?: current
        current = id
        onChange(id, before)
        return true
    }

    /** the relay connected the PC on this id: on the phone's own id, the one before it is not needed any more */
    @Synchronized
    fun worked(id: String) {
        if (id != current || before == null) return
        before = null
        onChange(id, null)
    }
}
