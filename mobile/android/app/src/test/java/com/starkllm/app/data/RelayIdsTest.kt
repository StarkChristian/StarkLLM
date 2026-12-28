package com.starkllm.app.data

import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.net.InetAddress

/**
 * Phones paired before 2.10 move from the PC's shared relay id to one of their own (docs/phone-away.md): hello names it,
 * the phone keeps it and opens the relay with it, with the shared id once when the relay does not know its own (404).
 */
class RelayIdsTest {
    private val shared = "S".repeat(22)
    private val own = "own-relay-id-0123456789abc"

    @Test
    fun helloMovesThePhoneToItsOwnIdAndKeepsTheSharedOneUntilItWorked() {
        val kept = mutableListOf<Pair<String, String?>>()
        val ids = RelayIds(shared) { now, before -> kept += now to before }
        assertEquals(listOf(shared), ids.list())
        assertTrue(ids.moveTo(own))
        assertEquals("its own id first, the shared one after it", listOf(own, shared), ids.list())
        assertFalse("named again: nothing new", ids.moveTo(own))
        assertFalse("the shared id named again: nothing new", ids.moveTo(shared))
        ids.answered(shared, 200, false)
        assertEquals("an answer on the shared id does not end the move", shared, ids.before)
        ids.answered(own, 403, true)
        assertEquals("a refusal on the own id does not end it", shared, ids.before)
        ids.answered(own, 200, false)
        assertNull(ids.before)
        assertEquals(listOf(own), ids.list())
        assertEquals(listOf(own to shared, own to null), kept)
    }

    @Test
    fun onlyAValidIdIsTaken() {
        val ids = RelayIds(shared)
        assertFalse(ids.moveTo(null))
        assertFalse(ids.moveTo("short"))
        assertFalse(ids.moveTo("not an id/../" + "x".repeat(22)))
        assertEquals(listOf(shared), ids.list())
    }

    @Test
    fun aStoredPairingInTheMiddleOfTheMoveStartsWithBoth() {
        assertEquals(listOf(own, shared), RelayIds(own, shared).list())
        assertEquals("the same id twice is one", listOf(own), RelayIds(own, own).list())
    }

    @Test
    fun aWrongDeviceOnTheSharedIdEndsTheMove() {
        val ids = RelayIds(own, shared)
        ids.answered(shared, 403, false)
        assertEquals("a 403 without wrong-device changes nothing", shared, ids.before)
        ids.answered(shared, 403, true)
        assertNull(ids.before)
        assertEquals(listOf(own), ids.list())
    }

    @Test
    fun helloReadsTheId() {
        assertEquals(own, json.decodeFromString(Hello.serializer(), """{"pc_name":"GEEKOM","relay_id":"$own"}""").relayId)
        assertNull("a PC from before, or a phone that has its own id already", json.decodeFromString(Hello.serializer(), """{"pc_name":"GEEKOM"}""").relayId)
        val odd = json.decodeFromString(Hello.serializer(), """{"pc_name":"GEEKOM","relay_id":12345}""")
        assertEquals("a number there does not spoil the hello", "GEEKOM", odd.pcName)
        assertNull(odd.relayId)
    }

    // ---- the relay's answer on each id (a fake relay)

    private val relay = MockWebServer()

    @Before
    fun start() = relay.start(InetAddress.getByName("127.0.0.1"), 0)

    @After
    fun stop() = relay.close()

    // the connection ends with the refusal, so no idle connection holds the fake relay open at the end
    private fun refuse(code: Int) = relay.enqueue(MockResponse.Builder().code(code).addHeader("Connection", "close").build())

    /** the relay connects the PC: it says "ready" */
    private fun connectThePc() = relay.enqueue(MockResponse.Builder().webSocketUpgrade(object : WebSocketListener() {
        override fun onOpen(webSocket: WebSocket, response: Response) {
            webSocket.send("""{"type":"ready"}""")
        }

        // the phone's close is answered, so the fake relay can shut down at the end of the test
        override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
            webSocket.close(1000, null)
        }
    }).build())

    private fun socket(ids: RelayIds) = RelaySocket("ws://127.0.0.1:${relay.port}", ids, OkHttpClient())

    private fun askedIds() = List(relay.requestCount) { relay.takeRequest().url.queryParameter("id") }

    @Test
    fun theOwnIdIsUsedFirst() {
        connectThePc()
        val ids = RelayIds(own, shared)
        val s = socket(ids)
        s.connect(null, 5_000)
        assertTrue(s.isConnected)
        assertEquals(listOf(own), askedIds())
        assertEquals(own, s.openedWith)
        assertEquals("the move ends with the PC's answer, not with the relay's", shared, ids.before)
        s.close()
    }

    @Test
    fun anOwnIdTheRelayDoesNotKnowFallsBackToTheSharedOne() {
        refuse(404)
        connectThePc()
        val ids = RelayIds(own, shared)
        val s = socket(ids)
        s.connect(null, 5_000)
        assertTrue(s.isConnected)
        assertEquals(listOf(own, shared), askedIds())
        assertEquals(shared, s.openedWith)
        assertEquals("still moving", shared, ids.before)
        s.close()
    }

    @Test
    fun everyConnectionAsksTheOwnIdFirst() {
        refuse(404)
        connectThePc()
        refuse(404)
        connectThePc()
        val ids = RelayIds(own, shared)
        socket(ids).apply { connect(null, 5_000); close() }
        val again = socket(ids)
        again.connect(null, 5_000)
        assertTrue(again.isConnected)
        assertEquals(listOf(own, shared, own, shared), askedIds())
        again.close()
    }

    @Test
    fun bothUnknownIsThePcNotBeingThere() {
        refuse(404)
        refuse(404)
        try {
            socket(RelayIds(own, shared)).connect(null, 5_000)
            fail("connected")
        } catch (e: RelayClosedException) {
            assertEquals(404, e.status)
        }
        assertEquals(listOf(own, shared), askedIds())
    }

    @Test
    fun anotherRefusalIsNotAskedAgainWithTheSharedId() {
        refuse(403)
        try {
            socket(RelayIds(own, shared)).connect(null, 5_000)
            fail("connected")
        } catch (e: RelayClosedException) {
            assertEquals(403, e.status)
        }
        assertEquals(listOf(own), askedIds())
    }
}
