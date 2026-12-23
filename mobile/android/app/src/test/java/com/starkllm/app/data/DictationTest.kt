package com.starkllm.app.data

import com.starkllm.app.UiState
import com.starkllm.app.writtenAgain
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.net.InetAddress

/**
 * Dictation: the PC chooses among the languages the user speaks; the phone never forces its own language on a
 * recording, still gets its text from a PC from before, and can have the same recording written down again.
 */
class DictationTest {
    private val pcCertificate = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val server = MockWebServer()
    private val pin = Pinning.fingerprintOf(pcCertificate.certificate)

    @Before
    fun start() {
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslSocketFactory())
        server.start(InetAddress.getByName("127.0.0.1"), 0)
    }

    @After
    fun stop() = server.close()

    private fun api() = StarkApi(listOf("127.0.0.1"), server.port, pin, "TOKEN")
    private fun reply(body: String, code: Int = 200) = server.enqueue(MockResponse.Builder().code(code).body(body).build())

    @Test
    fun theRecordingGoesWithTheUsersLanguagesAndWithoutAForcedLanguage() = runBlocking {
        reply("""{"text":" salam ","language":"fa","uncertain":true,"outside":false,"alternatives":["de"],"id":"abc","empty":false,"reason":null,"hold_seconds":120,"model":"base","parts":[],"seconds":2.1}""")
        val heard = api().transcribe(ByteArray(2000) { 1 }, "dictation.ogg", "audio/ogg", "de", listOf("de", "fa"))
        assertEquals(" salam ", heard.text)
        assertEquals("fa", heard.language)
        assertEquals(listOf("de"), heard.alternatives)
        assertTrue(heard.offersOther)
        val request = server.takeRequest()
        assertEquals("/api/v1/voice/transcribe", request.url.encodedPath)
        val sent = request.body!!.utf8()
        assertTrue(sent, Regex("name=\"languages\"[^-]*auto").containsMatchIn(sent))
        assertTrue(sent, Regex("name=\"ui_language\"[^-]*de").containsMatchIn(sent))
        assertTrue(sent, Regex("name=\"phone_languages\"[^-]*de,fa").containsMatchIn(sent))
        // "language" alone made the PC write a Persian sentence down as German on a German phone
        assertFalse(sent, sent.contains("name=\"language\""))
    }

    @Test
    fun aPhoneThatKnowsNoLanguagesLeavesTheFieldOut() = runBlocking {
        reply("""{"text":"Guten Tag"}""")
        api().transcribe(ByteArray(2000) { 1 }, "dictation.ogg", "audio/ogg", "de", emptyList())
        assertFalse(server.takeRequest().body!!.utf8().contains("phone_languages"))
    }

    @Test
    fun aPcFromBeforeStillGivesItsText() = runBlocking {
        reply("""{"text":"Guten Tag"}""")
        val heard = api().transcribe(ByteArray(2000) { 1 }, "dictation.ogg", "audio/ogg", "de", listOf("de", "fa"))
        assertEquals("Guten Tag", heard.text)
        assertNull(heard.id)
        assertFalse(heard.offersOther)
    }

    @Test
    fun silenceComesBackWithItsReason() = runBlocking {
        reply("""{"text":"","empty":true,"reason":"unclear","language":null,"alternatives":[]}""")
        val heard = api().transcribe(ByteArray(2000) { 1 }, "dictation.ogg", "audio/ogg", "de", listOf("de", "fa"))
        assertTrue(heard.text.isBlank() && heard.empty)
        assertEquals("unclear", heard.reason)
    }

    @Test
    fun theSameRecordingIsWrittenAgainAndThePcIsToldWhenTheTextWasSent() = runBlocking {
        reply("""{"text":"guten Tag","language":"de","id":"abc","alternatives":["fa"]}""")
        assertEquals("guten Tag", api().transcribeAgain("abc", "de").text)
        var request = server.takeRequest()
        assertEquals("/api/v1/voice/again", request.url.encodedPath)
        assertEquals("""{"id":"abc","language":"de"}""", request.body!!.utf8())
        reply("""{"propose":null}""")
        api().dictationDone("abc", kept = true)
        request = server.takeRequest()
        assertEquals("/api/v1/voice/done", request.url.encodedPath)
        assertEquals("""{"id":"abc","kept":true}""", request.body!!.utf8())
    }

    @Test
    fun theRecordingThatIsGoneIsToldApart() = runBlocking {
        reply("""{"detail":"gone"}""", 410)
        val e = runCatching { api().transcribeAgain("abc", "de") }.exceptionOrNull() as ApiException
        assertTrue(e.detail, e.detail.startsWith("410"))
    }

    @Test
    fun theOtherLanguageIsOfferedWheneverThePcHadMoreThanOne() {
        assertTrue(Transcription("x", "fa", uncertain = true, alternatives = listOf("de"), id = "a").offersOther)
        assertTrue(Transcription("x", "tr", outside = true, alternatives = listOf("de"), id = "a").offersOther)
        // sure, but wrong all the same: the user can still change it
        assertTrue(Transcription("x", "de", alternatives = listOf("fa"), id = "a").offersOther)
        assertFalse(Transcription("x", "de", uncertain = true, id = "a").offersOther)
        assertFalse(Transcription("x", "de", uncertain = true, alternatives = listOf("fa")).offersOther)
    }

    @Test
    fun aLanguageCountsOnlyWhenTheDictatedTextWasSent() {
        assertTrue(dictationKept("Wann ist die Rechnung vom Amt fällig?", "wann ist die Rechnung fällig"))
        assertFalse(dictationKept("etwas ganz anderes", "Wann ist die Rechnung fällig?"))
        assertFalse(dictationKept("", "Hallo"))
        assertFalse(dictationKept("Hallo", ""))
    }

    @Test
    fun writtenAgainTheNewTextTakesThePlaceOfTheFirstTry() {
        assertEquals("Frage: guten Tag", replaceDictated("Frage: salam chetori", "salam chetori", "guten Tag"))
        assertEquals("a b c", replaceDictated("a b a b", "a b", " c "))
        assertEquals("typed something else guten Tag", replaceDictated("typed something else", "salam", "guten Tag"))
    }

    @Test
    fun writtenAgainTheOfferTurnsRound() {
        val said = Transcription("salam", "fa", uncertain = true, alternatives = listOf("de", "ar"), id = "a")
        val after = UiState(dictation = said).writtenAgain("a", "de", "guten Tag")
        assertEquals("salam" to "guten Tag", after.redictated)
        assertEquals("de", after.dictation?.language)
        assertEquals(listOf("fa", "ar"), after.dictation?.alternatives)
        assertTrue(after.dictation!!.offersOther)
    }

    @Test
    fun aTextWrittenAgainAfterItWasSentDoesNotComeBack() {
        // sent meanwhile (no dictation any more), or another recording
        assertEquals(UiState(), UiState().writtenAgain("a", "de", "guten Tag"))
        val other = UiState(dictation = Transcription("x", "fa", id = "b"))
        assertEquals(other, other.writtenAgain("a", "de", "guten Tag"))
    }
}
