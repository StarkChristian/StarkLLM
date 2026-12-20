package com.starkllm.app.data

import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.MediaType
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import okhttp3.tls.HeldCertificate
import okio.Buffer
import okio.BufferedSource
import okio.ForwardingSink
import okio.ForwardingSource
import okio.blackholeSink
import okio.buffer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.net.ConnectException
import java.net.SocketException
import java.util.Base64
import java.util.Collections

/**
 * A question or an upload reaches the PC at most once, whichever way it goes (home, direct, relay): it moves on to the
 * next address only while nothing of it was sent. The network here is a fake (an OkHttp interceptor that answers in
 * place of the PC), so each failure can be put exactly before or after the body went out.
 */
class NoDoubleSendTest {
    /** what the fake network does with one try at one address */
    private enum class Fault {
        NONE,
        /** before anything was sent: no connection (name lookup, connect, TLS, pinning, direct preamble, relay channel) */
        CONNECT,
        /** the request went out completely, then the connection broke before the answer */
        AFTER_SENDING,
        /** the connection broke while the body was being written */
        WHILE_SENDING,
        /** the answer began (status, headers, some text), then the connection broke */
        WHILE_ANSWERING,
    }

    private class FakeNet : Interceptor {
        private val once = mutableMapOf<String, ArrayDeque<Fault>>()
        private val always = mutableMapOf<String, Fault>()
        /** every try that got past the connection: "host METHOD path" (the PC got the request, or part of it) */
        val reached: MutableList<String> = Collections.synchronizedList(mutableListOf())
        /** what made the connection fail before anything was sent, per host */
        val refusal = mutableMapOf<String, () -> Exception>()

        @Synchronized fun next(host: String, vararg faults: Fault) { once.getOrPut(host) { ArrayDeque() }.addAll(faults) }
        @Synchronized fun always(host: String, fault: Fault) { always[host] = fault }
        @Synchronized private fun fault(host: String) = once[host]?.removeFirstOrNull() ?: always[host] ?: Fault.NONE

        fun reachedWith(path: String) = synchronized(reached) { reached.filter { it.endsWith(" $path") } }   // another call may still add to it

        override fun intercept(chain: Interceptor.Chain): Response {
            val r = chain.request()
            val host = r.url.host
            val fault = fault(host)
            if (fault == Fault.CONNECT) throw (refusal[host]?.invoke() ?: ConnectException("Connection refused"))
            reached += "$host ${r.method} ${r.url.encodedPath}"
            if (fault == Fault.WHILE_SENDING) {
                val broken = object : ForwardingSink(blackholeSink()) {
                    override fun write(source: Buffer, byteCount: Long) { throw SocketException("Broken pipe") }
                }.buffer()
                r.body!!.writeTo(broken)
                broken.flush()
                fail("the body was written completely")
            }
            r.body?.writeTo(Buffer())
            if (fault == Fault.AFTER_SENDING) throw SocketException("Connection reset")
            return answer(r, host, fault == Fault.WHILE_ANSWERING)
        }

        private fun answer(r: Request, host: String, breaks: Boolean): Response {
            val via = when (host) { Relay.HOST -> "relay"; Direct.HOST -> "direct"; else -> "home" }
            val (code, text) = when (r.url.encodedPath) {
                "/phone/v1/hello" -> 200 to """{"pc_name":"GEEKOM","version":"2.7.0","device_id":"d1","signed_in":true,"via":"$via","via_relay":${via == "relay"}}"""
                "/phone/v1/direct/offer" -> 200 to """{"key_id":"${b64(8)}","key":"${b64(32)}","expires_in":900,"mapped":{"host":"203.0.113.7","port":40000}}"""
                "/api/v1/chat/" -> 200 to "Effi marries Instetten."
                "/api/v1/documents/3/upload" -> 200 to """{"id":9,"filename":"scan.jpg","status":"ok"}"""
                else -> 404 to """{"detail":"Not Found"}"""
            }
            return Response.Builder().request(r).protocol(Protocol.HTTP_1_1).code(code).message("OK")
                .header("X-Chat-ID", "42")
                .body(if (breaks) breaking(text) else text.toResponseBody("application/json".toMediaType()))
                .build()
        }

        private fun b64(n: Int) = Base64.getUrlEncoder().withoutPadding().encodeToString(ByteArray(n) { it.toByte() })

        /** an answer that breaks off after its text: the connection is reset */
        private fun breaking(text: String) = object : ResponseBody() {
            private val src = object : ForwardingSource(Buffer().writeUtf8(text)) {
                override fun read(sink: Buffer, byteCount: Long): Long {
                    val n = super.read(sink, byteCount)
                    if (n == -1L) throw SocketException("Connection reset")
                    return n
                }
            }.buffer()

            override fun contentType(): MediaType? = null
            override fun contentLength() = -1L
            override fun source(): BufferedSource = src
        }
    }

    private val net = FakeNet()
    private val pin = Pinning.fingerprintOf(HeldCertificate.Builder().build().certificate)
    private val base = OkHttpClient.Builder().addInterceptor(net).build()

    private fun api(addresses: List<String> = listOf("10.0.0.1", "10.0.0.2"), relay: Boolean = false) =
        StarkApi(addresses, 8443, pin, "TOKEN", base,
            relayUrl = if (relay) "wss://relay.example.org/v1" else null,
            relayId = if (relay) "phone-link-relay-id-0123456789" else null)

    private val question = ChatRequest(workspaceId = 3, message = "Whom does Effi marry?", language = "en")

    private fun ask(api: StarkApi, chats: MutableList<Int> = mutableListOf()) = runBlocking { api.ask(question, onChat = { chats += it }) { } }

    private fun assertSentOnly(block: () -> Unit): ApiException {
        try {
            block()
        } catch (e: ApiException) {
            assertEquals(Problem.SENT, e.problem)
            assertFalse("the pairing stays", e.problem.removesPairing)
            return e
        }
        fail("no error after the connection broke")
        throw AssertionError()
    }

    // ---- the rule

    @Test
    fun theRule() {
        assertTrue("nothing sent yet: the next address may have it", mayResend("POST", bodyStarted = false))
        assertFalse("a question that went out is never sent again", mayResend("POST", bodyStarted = true))
        assertTrue("a read may be repeated", mayResend("GET", bodyStarted = true))
        assertTrue(mayResend("PUT", bodyStarted = true))
        assertTrue(mayResend("DELETE", bodyStarted = true))
    }

    // ---- home addresses

    @Test
    fun aConnectFailureAtTheFirstAddressSendsTheQuestionOnceToTheSecond() {
        net.next("10.0.0.1", Fault.CONNECT)
        val chats = mutableListOf<Int>()
        assertEquals(42, ask(api(), chats))
        assertEquals(listOf("10.0.0.2 POST /api/v1/chat/"), net.reachedWith("/api/v1/chat/"))
        assertEquals(listOf(42), chats)
    }

    @Test
    fun aQuestionWhoseConnectionBrokeAfterSendingIsNotSentAgain() {
        net.next("10.0.0.1", Fault.AFTER_SENDING)
        assertSentOnly { ask(api()) }
        assertEquals(listOf("10.0.0.1 POST /api/v1/chat/"), net.reachedWith("/api/v1/chat/"))
    }

    @Test
    fun aQuestionSentInPartIsNotSentAgainEither() {
        net.next("10.0.0.1", Fault.WHILE_SENDING)
        assertSentOnly { ask(api()) }
        assertEquals(1, net.reachedWith("/api/v1/chat/").size)
    }

    @Test
    fun anAnswerThatBreaksOffDoesNotAskAgain() {
        net.next("10.0.0.1", Fault.WHILE_ANSWERING)
        val chats = mutableListOf<Int>()
        assertSentOnly { ask(api(), chats) }
        assertEquals(1, net.reachedWith("/api/v1/chat/").size)
        assertEquals("the chat is known, so the answer can be fetched later", listOf(42), chats)
    }

    @Test
    fun anUploadIsSentOnce() {
        net.next("10.0.0.1", Fault.AFTER_SENDING)
        assertSentOnly { runBlocking { api().upload(3, "scan.jpg", "jpeg bytes".toRequestBody("image/jpeg".toMediaType())) } }
        assertEquals(listOf("10.0.0.1 POST /api/v1/documents/3/upload"), net.reachedWith("/api/v1/documents/3/upload"))
    }

    @Test
    fun anUploadGoesToTheNextAddressWhenNothingWasSent() {
        net.next("10.0.0.1", Fault.CONNECT)
        val r = runBlocking { api().upload(3, "scan.jpg", "jpeg bytes".toRequestBody("image/jpeg".toMediaType())) }
        assertEquals(9, r.id)
        assertEquals(listOf("10.0.0.2 POST /api/v1/documents/3/upload"), net.reachedWith("/api/v1/documents/3/upload"))
    }

    @Test
    fun aReadThatBreaksBeforeItsAnswerIsTriedAgain() {
        // the request went out, the answer did not come: a read may go once more (and then on to the next address)
        net.next("10.0.0.1", Fault.AFTER_SENDING)
        assertEquals("GEEKOM", runBlocking { api().hello() }.pcName)
        assertEquals(listOf("10.0.0.1 GET /phone/v1/hello", "10.0.0.1 GET /phone/v1/hello"), net.reachedWith("/phone/v1/hello"))

        val net2 = FakeNet().apply { next("10.0.0.1", Fault.AFTER_SENDING, Fault.AFTER_SENDING) }
        val api2 = StarkApi(listOf("10.0.0.1", "10.0.0.2"), 8443, pin, "TOKEN", OkHttpClient.Builder().addInterceptor(net2).build())
        assertEquals("GEEKOM", runBlocking { api2.hello() }.pcName)
        assertEquals(listOf("10.0.0.1", "10.0.0.1", "10.0.0.2"), net2.reachedWith("/phone/v1/hello").map { it.substringBefore(' ') })
    }

    @Test
    fun nothingSentAnywhereIsUnreachableNotSent() {
        net.always("10.0.0.1", Fault.CONNECT)
        net.always("10.0.0.2", Fault.CONNECT)
        try {
            ask(api())
            fail("no error")
        } catch (e: ApiException) {
            assertEquals("the question may wait on the phone and be sent later", Problem.UNREACHABLE, e.problem)
        }
        assertEquals(emptyList<String>(), net.reached)
    }

    // ---- the relay

    @Test
    fun theRelayTakesTheQuestionOnceWhenHomeCannotBeReached() {
        net.always("10.0.0.1", Fault.CONNECT)
        assertEquals(42, ask(api(listOf("10.0.0.1"), relay = true)))
        assertEquals(listOf("${Relay.HOST} POST /api/v1/chat/"), net.reachedWith("/api/v1/chat/"))
    }

    @Test
    fun aRelayChannelThatDoesNotOpenSentNothing() {
        net.always("10.0.0.1", Fault.CONNECT)
        net.always(Relay.HOST, Fault.CONNECT)
        net.refusal[Relay.HOST] = { RelayClosedException(4404, "The PC is not connected to the relay") }
        try {
            ask(api(listOf("10.0.0.1"), relay = true))
            fail("no error")
        } catch (e: ApiException) {
            assertEquals(Problem.UNREACHABLE_AWAY, e.problem)
        }
        assertEquals(emptyList<String>(), net.reached)
    }

    @Test
    fun aQuestionThroughTheRelayIsNotSentAgainAfterTheConnectionBroke() {
        net.always("10.0.0.1", Fault.CONNECT)
        net.next(Relay.HOST, Fault.AFTER_SENDING)
        assertSentOnly { ask(api(listOf("10.0.0.1"), relay = true)) }
        assertEquals(listOf("${Relay.HOST} POST /api/v1/chat/"), net.reachedWith("/api/v1/chat/"))
    }

    // ---- the direct way

    /** away from home: the relay answers, then the PC offers a direct way that works (StarkApi.goDirect) */
    private fun awayWithDirectWay(): StarkApi {
        net.always("10.0.0.1", Fault.CONNECT)
        val api = api(listOf("10.0.0.1"), relay = true)
        runBlocking { api.hello() }
        val until = System.currentTimeMillis() + 10_000
        while (api.route != Route.DIRECT && System.currentTimeMillis() < until) Thread.sleep(20)
        assertEquals(Route.DIRECT, api.route)
        net.reached.clear()
        return api
    }

    @Test
    fun theDirectWayTakesTheQuestionOnce() {
        val api = awayWithDirectWay()
        assertEquals(42, ask(api))
        assertEquals(listOf("${Direct.HOST} POST /api/v1/chat/"), net.reachedWith("/api/v1/chat/"))
    }

    @Test
    fun aDirectWayRefusedBeforeSendingLeavesTheQuestionToTheRelay() {
        val api = awayWithDirectWay()
        net.next(Direct.HOST, Fault.CONNECT)
        net.refusal[Direct.HOST] = { DirectRefusedException("The PC did not accept the direct connection") }
        assertEquals(42, ask(api))
        assertEquals(listOf("${Relay.HOST} POST /api/v1/chat/"), net.reachedWith("/api/v1/chat/"))
    }

    @Test
    fun aQuestionOnTheDirectWayIsNotSentAgainThroughTheRelay() {
        val api = awayWithDirectWay()
        net.next(Direct.HOST, Fault.AFTER_SENDING)
        assertSentOnly { ask(api) }
        assertEquals(listOf("${Direct.HOST} POST /api/v1/chat/"), net.reachedWith("/api/v1/chat/"))
    }

    @Test
    fun aReadOnTheDirectWayMayStillGoThroughTheRelay() {
        val api = awayWithDirectWay()
        net.next(Direct.HOST, Fault.AFTER_SENDING)
        assertEquals("relay", runBlocking { api.hello() }.via)
        assertEquals(listOf(Direct.HOST, Relay.HOST), net.reachedWith("/phone/v1/hello").map { it.substringBefore(' ') })
    }
}
