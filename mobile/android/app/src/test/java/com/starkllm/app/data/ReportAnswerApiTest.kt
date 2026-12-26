package com.starkllm.app.data

import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import com.starkllm.app.offersReports
import java.net.InetAddress

/** Reporting an answer keeps the report on the user's own PC (AnswerReports.kt): the calls, and an older PC */
class ReportAnswerApiTest {
    private val pcCertificate = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val server = MockWebServer()

    @Before
    fun start() {
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslSocketFactory())
        server.start(InetAddress.getByName("127.0.0.1"), 0)
    }

    @After
    fun stop() = server.close()

    private fun api() = StarkApi(listOf("127.0.0.1"), server.port, Pinning.fingerprintOf(pcCertificate.certificate), "TOKEN")

    private fun reply(code: Int, body: String = "{}") = server.enqueue(MockResponse.Builder().code(code).body(body).build())

    @Test
    fun aReportIsPutOnThePcWithTheAnswer() = runBlocking {
        reply(200)
        assertEquals(Reported.DONE, api().reportAnswer(7, AnswerReport("wrong", "The date is the 3rd")))
        val r = server.takeRequest()
        assertEquals("PUT", r.method)
        assertEquals("/api/v1/chat/message/7/report", r.url.encodedPath)
        assertEquals("""{"reason":"wrong","note":"The date is the 3rd"}""", r.body?.utf8())
    }

    @Test
    fun withoutANoteOnlyTheReasonGoes() = runBlocking {
        reply(200)
        api().reportAnswer(7, AnswerReport("offensive"))
        assertEquals("""{"reason":"offensive"}""", server.takeRequest().body?.utf8())
    }

    @Test
    fun takingItBackDeletesIt() = runBlocking {
        reply(200)
        assertEquals(Reported.DONE, api().reportAnswer(7, null))
        val r = server.takeRequest()
        assertEquals("DELETE", r.method)
        assertEquals("/api/v1/chat/message/7/report", r.url.encodedPath)
    }

    @Test
    fun aPhoneLinkThatDoesNotKnowTheCallSaysSo() = runBlocking {
        reply(404, """{"error":"not-available-on-phone"}""")
        assertEquals(Reported.PC_CANNOT, api().reportAnswer(7, AnswerReport("other")))
        reply(405)
        assertEquals(Reported.PC_CANNOT, api().reportAnswer(7, AnswerReport("other")))
    }

    @Test
    fun anAnswerDeletedOnThePcIsGone() = runBlocking {
        reply(404, """{"detail":"Message not found"}""")
        assertEquals(Reported.GONE, api().reportAnswer(7, AnswerReport("other")))
    }

    @Test
    fun aLongNoteIsCutAtAWholeCharacter() {
        assertEquals(500, com.starkllm.app.AnswerReports.cut("a".repeat(600)).length)
        // counted in code points, as on the iPhone and the computer: an emoji is one, and never cut in half
        val cut = com.starkllm.app.AnswerReports.cut("a".repeat(499) + "\uD83D\uDE00" + "b")
        assertEquals("a".repeat(499) + "\uD83D\uDE00", cut)
        assertEquals(500, com.starkllm.app.AnswerReports.cut("\uD83D\uDE00".repeat(600)).codePointCount(0, 1000))
        assertEquals("short", com.starkllm.app.AnswerReports.cut("short"))
    }

    @Test
    fun onlyAPcThatKeepsReportsGetsTheReportButton() {
        assertFalse("an older PC", com.starkllm.app.UiState().offersReports)
        assertFalse(com.starkllm.app.UiState(hello = Hello(features = listOf(FEATURE_WEB_SEARCH))).offersReports)
        assertTrue(com.starkllm.app.UiState(hello = Hello(features = listOf(FEATURE_ANSWER_REPORTS))).offersReports)
    }

    @Test
    fun theChatTellsWhichAnswersAreReported() {
        val session = json.decodeFromString(Session.serializer(), """{"chat_id":3,"messages":[
            {"id":1,"role":"user","content":"Q"},
            {"id":2,"role":"assistant","content":"A","report":{"reason":"wrong"}},
            {"id":4,"role":"assistant","content":"B","report":null},
            {"id":5,"role":"assistant","content":"C"}]}""")
        assertEquals(listOf(false, true, false, false), session.messages.map { it.reported })
        assertEquals(AnswerReport("wrong"), session.messages[1].reportGiven)
        assertEquals(listOf(1, 2, 4, 5), session.messages.map { it.id })
    }
}
