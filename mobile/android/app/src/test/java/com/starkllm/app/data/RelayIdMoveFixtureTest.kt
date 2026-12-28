package com.starkllm.app.data

import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * The move to a relay id of the phone's own, case by case as the PC and the iPhone app read it: the shared cases in
 * desktop/test/fixtures/relay-id-move.json (written by desktop/phone-relay-ids.js).
 */
class RelayIdMoveFixtureTest {
    private val fixture: JsonObject by lazy {
        val path = "desktop/test/fixtures/relay-id-move.json"
        val file = generateSequence(File(System.getProperty("user.dir")).absoluteFile) { it.parentFile }
            .map { File(it, path) }.firstOrNull { it.isFile } ?: error("$path not found above ${System.getProperty("user.dir")}")
        json.parseToJsonElement(file.readText()).jsonObject
    }

    private class Ids(val relayUrl: String?, val ids: RelayIds?, val relayId: String?) {
        val now: List<String?> get() = listOf(relayUrl, ids?.current ?: relayId, ids?.before)
    }

    private fun text(e: JsonElement?): String? = (e as? JsonPrimitive)?.takeIf { it !is JsonNull }?.content

    /** as StarkApi does: relay ids only for a link with a relay */
    private fun link(o: JsonObject): Ids {
        val url = text(o["relayUrl"])
        val id = text(o["relayId"])
        val ids = if (Relay.validUrl(url) && id != null && Relay.ID.matches(id)) RelayIds(id, text(o["oldRelayId"])) else null
        return Ids(url, ids, id)
    }

    private fun then(o: JsonObject) = listOf(text(o["relayUrl"]), text(o["relayId"]), text(o["oldRelayId"]))

    @Test
    fun everyHelloCase() {
        val cases = fixture["hello"]!!.jsonArray
        assertTrue(cases.size >= 21)
        for (c in cases.map { it.jsonObject }) {
            val name = c["name"]!!.jsonPrimitive.content
            val l = link(c["link"]!!.jsonObject)
            // the hello as the phone reads it from the PC
            val hello = json.decodeFromString(Hello.serializer(), c["hello"].toString())
            // a pairing without a relay may be given one (relay_url); one with a relay moves its id (StarkApi.heard)
            val taken = if (l.ids == null) relayToTake(l.relayUrl, hello) else null
            if (taken == null) l.ids?.moveTo(hello.relayId)
            assertEquals(name, then(c["then"]!!.jsonObject), taken?.let { listOf(it.first, it.second, null) } ?: l.now)
        }
    }

    /** RelaySocket.connect: the next id only after a 404; the PC's answer goes to RelayIds.answered (StarkApi) */
    @Test
    fun everyConnectCase() {
        val cases = fixture["connect"]!!.jsonArray
        assertTrue(cases.size >= 6)
        for (c in cases.map { it.jsonObject }) {
            val name = c["name"]!!.jsonPrimitive.content
            val ids = link(c["link"]!!.jsonObject).ids!!
            val answers = c["answers"]!!.jsonObject.mapValues { it.value.jsonPrimitive.content }
            val tried = mutableListOf<String>()
            for (id in ids.list()) {
                tried += id
                when (val answer = answers[id] ?: error("$name: no answer for $id")) {
                    "404" -> continue
                    "timeout" -> {}
                    else -> ids.answered(id, answer.toInt(), answer == "403")
                }
                break
            }
            assertEquals(name, c["tried"]!!.jsonArray.map { it.jsonPrimitive.content }, tried)
            assertEquals(name, then(c["then"]!!.jsonObject).drop(1), listOf(ids.current, ids.before))
        }
    }
}
