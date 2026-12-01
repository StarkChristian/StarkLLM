package com.starkllm.app.data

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
import java.io.File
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
        val heard = api().transcribe(ByteArray(2000) { 1 }, "dictation.ogg", "audio/ogg", "de")
        assertEquals(" salam ", heard.text)
        assertEquals("fa", heard.language)
        assertEquals(listOf("de"), heard.alternatives)
        assertTrue(heard.offersOther)
        val request = server.takeRequest()
        assertEquals("/api/v1/voice/transcribe", request.url.encodedPath)
        val sent = request.body!!.utf8()
        assertTrue(sent, Regex("name=\"languages\"[^-]*auto").containsMatchIn(sent))
        assertTrue(sent, Regex("name=\"ui_language\"[^-]*de").containsMatchIn(sent))
        // "language" alone made the PC write a Persian sentence down as German on a German phone
        assertFalse(sent, sent.contains("name=\"language\""))
    }

    @Test
    fun aPcFromBeforeStillGivesItsText() = runBlocking {
        reply("""{"text":"Guten Tag"}""")
        val heard = api().transcribe(ByteArray(2000) { 1 }, "dictation.ogg", "audio/ogg", "de")
        assertEquals("Guten Tag", heard.text)
        assertNull(heard.id)
        assertFalse(heard.offersOther)
    }

    @Test
    fun silenceComesBackWithItsReason() = runBlocking {
        reply("""{"text":"","empty":true,"reason":"unclear","language":null,"alternatives":[]}""")
        val heard = api().transcribe(ByteArray(2000) { 1 }, "dictation.ogg", "audio/ogg", "de")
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
    fun theOtherLanguageIsOfferedOnlyWhenThePcWasUnsure() {
        assertTrue(Transcription("x", "fa", uncertain = true, alternatives = listOf("de"), id = "a").offersOther)
        assertTrue(Transcription("x", "tr", outside = true, alternatives = listOf("de"), id = "a").offersOther)
        assertFalse(Transcription("x", "de", alternatives = listOf("fa"), id = "a").offersOther)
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
    fun theAppNoLongerSendsThePhonesLanguageWithARecording() {
        val vm = File("src/main/java/com/starkllm/app/AppViewModel.kt").readText()
        val api = File("src/main/java/com/starkllm/app/data/StarkApi.kt").readText()
        assertFalse(api.contains("addFormDataPart(\"language\""))
        assertTrue(vm.contains("dictationSent(question)"))
        // the new texts exist in every language of the app
        val folders = File("src/main/res").listFiles { f -> f.name.startsWith("values") && File(f, "strings.xml").exists() && File(f, "strings.xml").readText().contains("\"dictation_empty\"") }!!
        assertEquals(10, folders.size)
        for (f in folders) for (name in listOf("dictation_written_as", "dictation_change_to", "dictation_keep", "dictation_unclear", "dictation_gone")) {
            assertTrue("${f.name} $name", File(f, "strings.xml").readText().contains("\"$name\""))
        }
    }
}
