package com.starkllm.app.ui

import android.content.Context
import android.media.AudioManager
import android.net.Uri
import android.system.ErrnoException
import android.system.OsConstants
import androidx.camera.core.CameraState
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.R
import com.starkllm.app.data.LocalFileException
import com.starkllm.app.data.QuestionQueue
import com.starkllm.app.data.isNoSpace
import com.starkllm.app.notKept
import okio.Buffer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.io.FileNotFoundException
import java.io.IOException
import java.io.InputStream
import java.util.Locale

/** Words, numbers and reasons. Persian and Arabic signs are code points (scripts/check-languages.py). */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class WordsTest {
    /**
     * The parts of the app's own lines: a middle dot, and in Persian and Arabic the Arabic comma, never a middle dot,
     * which next to their digits reads as a zero ("in 4 days" in Persian looked like "0 4 days", 2.8.1)
     */
    @Test
    fun `the separator of a line cannot be taken for a digit in Persian and Arabic`() {
        for (l in listOf("fa", "ar")) {
            val locale = Locale.forLanguageTag(l)
            assertEquals("\u060C ", Words.separator(locale))
            val line = Words.parts(listOf("Finanzamt", Words.digits("4", locale)), locale)
            assertFalse(line, line.contains('\u00B7'))
            assertEquals("\u2068Finanzamt\u2069\u060C \u2068${Words.digits("4", locale)}\u2069", line)
        }
        for (l in listOf("en", "de", "zh", "ja")) assertEquals(" · ", Words.separator(Locale.forLanguageTag(l)))
    }

    private val context = ApplicationProvider.getApplicationContext<Context>()
    private fun l(tag: String) = Locale.forLanguageTag(tag)

    @Test
    fun commasOfTheLanguages() {
        assertEquals(listOf(", ", "\u060C ", "\u060C ", "\u3001", "\u3001"), listOf("de", "fa", "ar", "zh-CN", "ja").map { Words.comma(l(it)) })
    }

    @Test
    fun addressesKeepTheirOrderInPersianAndArabic() {
        val list = listOf("192.168.0.10", "10.0.0.4")
        assertEquals("192.168.0.10, 10.0.0.4", Words.addresses(list, l("de")))
        for (tag in listOf("fa", "ar")) {
            assertEquals("\u200F\u2066192.168.0.10\u2069\u060C \u206610.0.0.4\u2069", Words.addresses(list, l(tag)))
        }
    }

    @Test
    fun ourNumbersAreInTheDigitsOfTheLanguage() {
        assertEquals("\u06F1\u06F2", Words.number("12", l("fa")))
        assertEquals("1200", Words.number("1200", l("de")))
        assertEquals("a quoted number is not touched", "1.240,00 EUR", Words.number("1.240,00 EUR", l("fa")))
    }

    @Test
    fun arabicHasEasternArabicDigitsPersianItsOwnTheOthersLatin() {
        val ar = l("ar")
        assertEquals("\u0661\u0662", Words.number("12", ar))
        assertEquals("\u0662\u0660", Words.number(20L, ar))
        assertEquals("\u0663 \u0661\u0662:\u0660\u0665", Words.digits("3 12:05", ar))
        assertEquals("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", Words.digits("0123456789", ar))
        assertEquals("\u06F1\u06F2", Words.digits("12", l("fa")))
        assertEquals("\u06F1\u06F2", Words.number(12L, l("fa")))
        for (tag in listOf("en", "de", "es", "tr")) {
            assertEquals(tag, "12", Words.digits("12", l(tag)))
            assertEquals(tag, "1200", Words.number(1200L, l(tag)))
        }
        assertEquals("a quoted amount is not touched", "1.240,00 EUR", Words.number("1.240,00 EUR", ar))
    }

    @Test
    fun aLetterLineHasTheDotBetweenAndNoIsolates() {
        assertEquals("Stadtwerke \u00B7 486,00 EUR", Words.letterLine(listOf(" Stadtwerke ", "486,00 EUR")))
        assertEquals("486,00 EUR", Words.letterLine(listOf("", "486,00 EUR")))
        assertEquals("1.240,00\u00A0EUR", Words.amount(" 1.240,00 EUR "))
        assertTrue(Words.letterLine(listOf("Stadtwerke", "1,00 EUR")).none { it in '\u2066'..'\u2069' })
    }

    @Test
    fun aFullQueueInArabicSaysTwentyInArabicDigits() {
        assertEquals("\u0662\u0660", notKept(QuestionQueue.Added.FULL, l("ar")).arg)
        assertEquals("20", notKept(QuestionQueue.Added.FULL, l("en")).arg)
    }

    @Test
    fun whyAQuestionWasNotKept() {
        val full = notKept(QuestionQueue.Added.FULL, l("fa"))
        assertEquals(R.string.queue_full, full.text)
        assertEquals("\u06F2\u06F0", full.arg)
        assertTrue(context.getString(full.text!!, "20").contains("20"))
        assertEquals(R.string.queue_not_kept, notKept(QuestionQueue.Added.NOT_WRITTEN).text)
    }

    @Test
    fun aQuestionThatCouldNotBeKeptGoesBeforeWhatWasTyped() {
        assertEquals("When?", withDraft("When?", ""))
        assertEquals("When?", withDraft("When?", "When?"))
        assertEquals("When?@nAnd how much?".replace("@n", "${10.toChar()}"), withDraft("When?", "And how much?"))
    }

    @Test
    @Config(qualifiers = "ar")
    fun oneAndTwoInArabicAreWords() {
        val r = context.resources
        assertEquals("\u062e\u0644\u0627\u0644 \u064a\u0648\u0645\u064a\u0646", r.getQuantityString(R.plurals.deadline_in_days, 2, 2))
        for (id in listOf(R.plurals.deadline_in_days, R.plurals.widget_locked)) {
            for (n in 1..2) assertTrue(r.getQuantityString(id, n, n).none { it.isDigit() })
            for (n in listOf(0, 3, 11, 100)) assertTrue("$n", r.getQuantityString(id, n, n).any { it.isDigit() })
        }
    }

    @Test
    fun noTextOfAnyLanguageHasOtherPlaceholdersThanEnglish() {
        val english = texts("")
        for (dir in listOf("-de", "-es", "-fr", "-it", "-tr", "-ar", "-fa", "-ja", "-zh")) {
            for ((key, text) in texts(dir)) assertEquals("$dir $key", holes(english.getValue(key)), holes(text))
        }
    }

    private fun holes(s: String) = Regex("%[0-9]+[$][a-z]").findAll(s).map { it.value }.toSortedSet()

    private fun texts(dir: String): Map<String, String> =
        Regex("<string name=\"([^\"]+)\"[^>]*>(.*?)</string>", RegexOption.DOT_MATCHES_ALL)
            .findAll(java.io.File("src/main/res/values$dir/strings.xml").readText()).associate { it.groupValues[1] to it.groupValues[2] }

    @Test
    fun aFullPhoneIsRecognised() {
        assertTrue(isNoSpace(IOException("write", ErrnoException("write", OsConstants.ENOSPC))))
        assertTrue(isNoSpace(FileNotFoundException("open failed: ENOSPC (No space left on device)")))
        assertFalse(isNoSpace(FileNotFoundException("open failed: ENOENT")))
    }

    private fun written(stream: () -> InputStream): Throwable? {
        val uri = Uri.parse("content://com.example.files/a.pdf")
        shadowOf(context.contentResolver).registerInputStreamSupplier(uri) { stream() }
        return runCatching { UriBody(context, uri, "application/pdf").writeTo(Buffer()) }.exceptionOrNull()
    }

    @Test
    fun aFileThatCannotBeReadSaysWhy() {
        val gone = written { throw IllegalStateException("gone") }
        assertTrue("$gone", gone is LocalFileException && !gone.noSpace)
        val full = written {
            object : InputStream() {
                override fun read(): Int = throw IOException(ErrnoException("read", OsConstants.ENOSPC))
                override fun read(b: ByteArray, off: Int, len: Int): Int = read()
            }
        }
        assertTrue("$full", full is LocalFileException && full.noSpace)
        assertEquals(null, written { "abc".byteInputStream() })
    }

    @Test
    fun theMicrophoneIsNotUsedDuringACall() {
        val audio = context.getSystemService(AudioManager::class.java)
        audio.mode = AudioManager.MODE_IN_CALL
        assertFalse(Dictation(context).start())
        audio.mode = AudioManager.MODE_IN_COMMUNICATION
        assertFalse(Dictation(context).start())
    }

    @Test
    fun aCameraThatIsSwitchedOffIsSaidAtOnceABusyOneAfterAMoment() {
        assertEquals(0L, cameraPatience(CameraState.ERROR_CAMERA_DISABLED))
        assertEquals(0L, cameraPatience(CameraState.ERROR_CAMERA_FATAL_ERROR))
        assertTrue(cameraPatience(CameraState.ERROR_CAMERA_IN_USE) > 0)
    }
}
