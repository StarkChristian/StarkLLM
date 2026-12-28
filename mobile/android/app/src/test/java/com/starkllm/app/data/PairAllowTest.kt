package com.starkllm.app.data

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.io.File
import java.net.InetAddress
import java.util.concurrent.TimeUnit

/** Pairing waits for "Allow" on the computer (desktop/pair-confirm.js): the shared code, the nonce, the answers, Cancel */
class PairAllowTest {
    private val pcCertificate = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val server = MockWebServer()

    @Before
    fun start() {
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslSocketFactory())
        server.start(InetAddress.getByName("127.0.0.1"), 0)
    }

    @After
    fun stop() = server.close()

    private fun api() = StarkApi(listOf("127.0.0.1"), server.port, Pinning.fingerprintOf(pcCertificate.certificate), token = null)

    private fun reply(code: Int, body: String) = server.enqueue(MockResponse.Builder().code(code).body(body).build())

    @Test
    fun theCodeIsTheSameAsOnTheComputer() {
        // the cases the desktop test checks too (desktop/test/fixtures/pair-match.json)
        val cases = json.parseToJsonElement(File("../../../desktop/test/fixtures/pair-match.json").readText()).jsonObject["cases"]!!.jsonArray
        assertTrue(cases.size >= 3)
        for (c in cases.map { it as JsonObject }) {
            val s = { k: String -> c[k]!!.jsonPrimitive.content }
            assertEquals(s("nonce"), s("code"), PairMatch.code(s("c"), s("f"), s("nonce")))
        }
    }

    @Test
    fun eachTryHasItsOwnNonceThatTheComputerTakes() {
        val a = PairMatch.nonce()
        assertTrue(a, PairMatch.validNonce(a))
        assertNotEquals(a, PairMatch.nonce())
        val info = PairingInfo("PC", listOf("192.168.0.2"), 8443, "A".repeat(43), "TESTCODE-0123456789abcdef")
        val (nonce, match) = info.newTry()
        assertEquals(PairMatch.code(info.code, info.fingerprint, nonce), match)
        assertTrue(Regex("^[0-9]{6}$").matches(match))
    }

    @Test
    fun theNonceGoesWithThePairing() = runBlocking {
        reply(200, """{"device_id":"d1","token":"t1","pc_name":"PC","level":"ask"}""")
        val r = api().pair("CODE-0123456789abcdef", "Phone", nonce = "bm9uY2Utb25lLTE2Ynl0ZQ")
        assertEquals("ask", r.level)
        val body = json.parseToJsonElement(server.takeRequest().body!!.utf8()).jsonObject
        assertEquals("bm9uY2Utb25lLTE2Ynl0ZQ", body["nonce"]!!.jsonPrimitive.content)
        assertEquals("CODE-0123456789abcdef", body["code"]!!.jsonPrimitive.content)
    }

    @Test
    fun eachAnswerOfTheComputerHasItsOwnProblem() = runBlocking {
        for ((code, body, problem) in listOf(
            Triple(403, """{"error":"pairing-refused"}""", Problem.PAIR_REFUSED),
            Triple(410, """{"error":"pairing-timeout"}""", Problem.PAIR_TIMEOUT),
            Triple(409, """{"error":"pairing-busy"}""", Problem.PAIR_BUSY),
            Triple(410, """{"error":"pairing-closed"}""", Problem.CODE_CLOSED),
        )) {
            reply(code, body)
            try {
                api().pair("CODE-0123456789abcdef", "Phone", nonce = PairMatch.nonce())
                fail("$body was taken as paired")
            } catch (e: ApiException) {
                assertEquals(body, problem, e.problem)
            }
        }
    }

    @Test
    fun cancelEndsTheRequestThatWaitsForAllow() = runBlocking {
        // the computer holds the request open while it asks its person (up to 2 minutes)
        server.enqueue(MockResponse.Builder().code(200).body("""{"device_id":"d1","token":"t1"}""").headersDelay(60, TimeUnit.SECONDS).build())
        val sent = CompletableDeferred<Unit>()
        val waiting = async(Dispatchers.IO) {
            api().pair("CODE-0123456789abcdef", "Phone", nonce = PairMatch.nonce()).also { sent.complete(Unit) }
        }
        val request = server.takeRequest()
        assertEquals("/phone/v1/pair", request.url.encodedPath)
        val began = System.currentTimeMillis()
        waiting.cancel()
        withTimeout(5_000) { runCatching { waiting.await() } }
        assertTrue("Cancel took ${System.currentTimeMillis() - began} ms", System.currentTimeMillis() - began < 3_000)
        assertTrue("a cancelled pairing gave a result", !sent.isCompleted)
    }
}
