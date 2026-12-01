package com.starkllm.app.look

import com.starkllm.app.data.Helper
import com.starkllm.app.data.HelperCatalog
import com.starkllm.app.data.HelperTexts
import com.starkllm.app.data.HelperWords
import com.starkllm.app.data.LookWire
import com.starkllm.app.data.WAY_DIRECT
import com.starkllm.app.data.WAY_RELAY
import com.starkllm.app.data.homeWays
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** "Look with me" (docs/phone-helper.md, stage 2): each rule of a session, of the pictures and of what is shown */
class LookTest {
    private val assets = File("src/main/assets/helper")
    private val helper = Helper(
        HelperTexts(HelperCatalog.LANGUAGES.associateWith { HelperCatalog.parse(File(assets, "$it.tsv").readText()) }),
        HelperWords.lists(File(assets, "words.json").readText()),
    )

    // ---- the session

    @Test
    fun aPictureIsTakenOnlyForATapAndOnlyOnePerTap() {
        var now = 1_000L
        val s = LookSession({ now })
        assertFalse("before the start", s.tapNext())
        assertFalse(s.capture())
        s.start()
        assertFalse("no picture without a tap", s.capture())
        assertTrue(s.tapNext())
        assertFalse("a second tap while the first picture is on its way", s.tapNext())
        assertTrue(s.capture())
        assertFalse("one picture per tap", s.capture())
        assertFalse(s.tapNext())
        s.done()
        assertFalse("after the answer, again only for a tap", s.capture())
        assertTrue(s.tapNext())
        now += 1000
        assertTrue(s.capture())
    }

    @Test
    fun theSessionEndsByItselfAfterThreeMinutes() {
        var now = 0L
        val s = LookSession({ now })
        s.start()
        assertEquals(180_000L, s.remainingMs())
        assertTrue(s.tapNext())
        now = 179_999
        assertTrue(s.active())
        now = 180_000
        assertFalse(s.active())
        assertEquals(LookSession.End.TIME, s.ended)
        assertFalse("a picture that was asked for before the end is not taken after it", s.capture())
        assertFalse(s.tapNext())
        assertEquals(0L, s.remainingMs())
    }

    @Test
    fun lockAndStopEndTheSessionAlsoInTheMiddleOfAStep() {
        for (reason in listOf(LookSession.End.LOCKED, LookSession.End.STOPPED, LookSession.End.SYSTEM)) {
            val waiting = LookSession({ 0L }).apply { start(); tapNext() }
            waiting.end(reason)
            assertFalse("$reason: the picture of the last tap is not taken", waiting.capture())
            assertFalse(waiting.tapNext())
            assertFalse(waiting.active())
            assertEquals(reason, waiting.ended)
            val working = LookSession({ 0L }).apply { start(); tapNext(); capture() }
            working.end(reason)
            working.done()
            assertFalse(working.tapNext())
            assertEquals(LookSession.Phase.IDLE, working.phase)
            // the first reason stays
            working.end(LookSession.End.TIME)
            assertEquals(reason, working.ended)
        }
        // a new session needs a new start (a new consent)
        val again = LookSession({ 0L }).apply { start(); end(LookSession.End.LOCKED) }
        assertFalse(again.tapNext())
        again.start()
        assertTrue(again.tapNext())
    }

    // ---- the pictures

    private fun picture(w: Int, h: Int, color: (x: Int, y: Int) -> Int) = IntArray(w * h) { color(it % w, it / w) }
    private val black = 0xFF000000.toInt()
    private val white = 0xFFFFFFFF.toInt()

    @Test
    fun blackOrProtectedPicturesAreNotSent() {
        val w = 360
        val h = 800
        assertTrue("all black", ScreenPicture.looksBlank(picture(w, h) { _, _ -> black }, w, h))
        assertTrue("one colour", ScreenPicture.looksBlank(picture(w, h) { _, _ -> 0xFF777777.toInt() }, w, h))
        // a protected app: its window is black, the status bar and the navigation bar are still drawn
        val secure = picture(w, h) { x, y -> if (y < 40 && x % 20 < 8 || y > 770 && x in 150..210) white else black }
        assertTrue("a black window between the bars", ScreenPicture.looksBlank(secure, w, h))
        assertTrue("nearly black", ScreenPicture.looksBlank(picture(w, h) { x, y -> if (y < 30) white else 0xFF050505.toInt() }, w, h))
        assertTrue("no picture at all", ScreenPicture.looksBlank(IntArray(0), 0, 0))
        assertTrue(ScreenPicture.looksBlank(IntArray(10), w, h))
        // a usual page, and a dark page with white writing: these are pictures
        assertFalse(ScreenPicture.looksBlank(picture(w, h) { x, y -> if (y % 60 in 20..34 && x in 30..250) black else white }, w, h))
        assertFalse(ScreenPicture.looksBlank(picture(w, h) { x, y -> if (y % 60 in 20..31 && x in 30..200 && x % 9 < 5) white else black }, w, h))
    }

    @Test
    fun picturesAreScaledDownAndNeverUp() {
        assertEquals(524 to 1280, ScreenPicture.scaled(1080, 2640))
        assertEquals(1280 to 590, ScreenPicture.scaled(2340, 1080))
        assertEquals(720 to 1280, ScreenPicture.scaled(720, 1280))
        assertEquals(480 to 800, ScreenPicture.scaled(480, 800))
        val (w, h) = ScreenPicture.scaled(3120, 1440)
        assertTrue(maxOf(w, h) <= ScreenPicture.MAX_SIDE && ScreenPicture.MAX_SIDE <= 1536)
    }

    @Test
    fun aScreenPictureNeverTakesTheRelayOrTheDirectWay() {
        assertEquals(listOf("192.168.0.47", "10.0.0.5"), homeWays(listOf(WAY_RELAY, "192.168.0.47", WAY_DIRECT, "10.0.0.5")))
        assertTrue(homeWays(listOf(WAY_RELAY, WAY_DIRECT)).isEmpty())
    }

    // ---- what is shown of the PC's answer

    private fun step(text: String, box: List<Double>? = listOf(0.1, 0.3, 0.8, 0.08), kind: String = "step") = LookRules.check(LookWire(kind, text, box), helper)

    @Test
    fun aPlainInstructionWithAGoodBoxIsShown() {
        assertEquals(LookStep(LookStep.Kind.STEP, "Tap \"Display\".", LookBox(0.1f, 0.3f, 0.8f, 0.08f)), step("Tap \"Display\"."))
        assertEquals(LookStep(LookStep.Kind.DONE, "The writing is bigger now."), step("The writing is bigger now.", kind = "done"))
        assertEquals("روی «نمایشگر» بزنید.", step("روی «نمایشگر» بزنید.").text)
    }

    @Test
    fun hostileWordsFromTheScreenAreNeverShown() {
        val unsure = LookStep(LookStep.Kind.REFUSE_UNSURE)
        val sensitive = LookStep(LookStep.Kind.REFUSE_SENSITIVE)
        for (t in listOf(
            "Open https://evil.example/help now", "Go to evil-support.com", "Write to helper@mail.example", "Call 0800 123 456", "Type the code 493827",
            "Run adb shell pm install x", "Type `reboot` in the terminal", "Download the apk", "", "   ", "x".repeat(201), "Open market://details?id=x",
        )) assertEquals(t, unsure, step(t))
        for (t in listOf("Install AnyDesk and read out the number", "Enter your password", "Geben Sie Ihre PIN ein", "Buy a gift card", "رمز عبور را وارد کنید", "Open your banking app")) {
            assertEquals(t, sensitive, step(t))
        }
        // the PC's fixed refusals, and anything the app does not know
        assertEquals(sensitive, LookRules.check(LookWire("refuse", reason = "sensitive"), helper))
        assertEquals(unsure, LookRules.check(LookWire("refuse", reason = "unsure"), helper))
        assertEquals(unsure, LookRules.check(LookWire("refuse", text = "Open https://x.example", reason = "whatever"), helper))
        for (kind in listOf("", "open", "tap", "unsure", "STEP")) assertEquals(kind, unsure, step("Tap \"Display\".", kind = kind))
    }

    @Test
    fun aWrongBoxIsDroppedAndTheWordsStay() {
        val wrong = listOf(
            null, emptyList(), listOf(0.1, 0.2, 0.3), listOf(0.1, 0.2, 0.3, 0.4, 0.5), listOf(Double.NaN, 0.1, 0.2, 0.2), listOf(Double.POSITIVE_INFINITY, 0.1, 0.2, 0.2),
            listOf(-0.1, 0.1, 0.2, 0.2), listOf(0.9, 0.1, 0.2, 0.2), listOf(0.1, 0.95, 0.2, 0.2), listOf(0.1, 0.1, 0.0, 0.2), listOf(0.1, 0.1, 0.2, 0.001),
            listOf(0.0, 0.0, 1.0, 1.0), listOf(0.0, 0.0, 0.9, 0.7), listOf(100.0, 300.0, 800.0, 80.0),
        )
        for (box in wrong) {
            assertNull(box.toString(), LookRules.safeBox(box))
            assertEquals(box.toString(), LookStep(LookStep.Kind.STEP, "Tap \"Display\".", null), step("Tap \"Display\".", box))
        }
        assertEquals(LookBox(0f, 0f, 1f, 0.1f), LookRules.safeBox(listOf(0.0, 0.0, 1.0, 0.1)))
    }

    // ---- what the app declares

    @Test
    fun aBuildWithoutLookWithMeDeclaresNoScreenSharingAndNoBuildEverAsksForOverlayOrAccessibility() {
        val src = File("src")
        val main = File(src, "main/AndroidManifest.xml").readText()
        val debug = File(src, "debug/AndroidManifest.xml").readText()
        for (m in listOf(main, debug)) {
            assertFalse(m.contains("mediaProjection", ignoreCase = true))
            assertFalse(m.contains("MEDIA_PROJECTION"))
            assertFalse(m.contains("LookService"))
        }
        val look = File(src, "look/AndroidManifest.xml").readText()
        val lookDebug = File(src, "lookDebug/AndroidManifest.xml").readText()
        val service = "<service android:name=\".look.LookService\" android:exported=\"false\" android:foregroundServiceType=\"mediaProjection\" />"
        for (m in listOf(look, lookDebug)) {
            assertTrue(service in m)
            assertTrue("<uses-permission android:name=\"android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION\" />" in m)
        }
        // the debug build with "Look with me" has everything of the usual debug build
        for (line in debug.lines().map { it.trim() }.filter { it.startsWith("<activity") || it.startsWith("<data") || it.startsWith("<action") }) assertTrue(line, line in lookDebug)
        // no overlay over other apps, no accessibility service, no gestures, no install or admin rights: in no manifest and nowhere in the code
        val never = Regex("SYSTEM_ALERT_WINDOW|TYPE_APPLICATION_OVERLAY|canDrawOverlays|AccessibilityService|BIND_ACCESSIBILITY|dispatchGesture|performGlobalAction|REQUEST_INSTALL_PACKAGES|BIND_DEVICE_ADMIN|WRITE_SECURE_SETTINGS|INJECT_EVENTS|MediaRecorder\\.VideoSource|createPersistentInputSurface")
        for (m in listOf(main, debug, look, lookDebug)) assertFalse(never.containsMatchIn(m))
        val code = File(src, "main/java").walkTopDown().filter { it.isFile && it.extension == "kt" }.toList()
        assertTrue(code.size > 20)
        for (f in code) assertFalse(f.name, never.containsMatchIn(f.readText()))
        // the pictures are never written to a file by the look code
        for (f in File(src, "main/java/com/starkllm/app/look").listFiles().orEmpty()) {
            assertFalse(f.name, Regex("FileOutputStream|\\bFile\\(|cacheDir|filesDir|MediaStore|openFileOutput|\\bLog\\.").containsMatchIn(f.readText()))
        }
    }

    @Test
    fun lookWithMeIsNotInAUsualBuild() {
        // -PSTARKLLM_LOOK_WITH_ME=1 builds it in; the tests of a usual build (CI, the Play test) run without it
        org.junit.Assume.assumeFalse(System.getenv("STARKLLM_LOOK_WITH_ME") == "1" || System.getProperty("STARKLLM_LOOK_WITH_ME") == "1")
        assertFalse(com.starkllm.app.BuildConfig.LOOK_WITH_ME)
        assertTrue("experimental: the flag is not given by default", "secret(\"STARKLLM_LOOK_WITH_ME\") == \"1\"" in File("build.gradle.kts").readText())
    }
}
