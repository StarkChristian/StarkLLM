package com.starkllm.app.pc

import android.app.Application
import android.os.Looper
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.AppViewModel
import com.starkllm.app.Notice
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.data.Link
import com.starkllm.app.data.LinkStore
import com.starkllm.app.data.NetworkLevel
import com.starkllm.app.data.PairingInfo
import com.starkllm.app.data.Problem
import com.starkllm.app.data.QuestionQueue
import com.starkllm.app.data.QueuedQuestion
import com.starkllm.app.data.StarkApi
import com.starkllm.app.ui.mayChoose
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.time.Duration

/** The whole app model against the real phone link of the PC (desktop/phonelink.js): roles, waiting questions, switching */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class RealPcTest {
    private val app = ApplicationProvider.getApplicationContext<Application>()
    private val pcs = mutableListOf<RealPc>()
    private val models = mutableListOf<AppViewModel>()

    @Before
    fun keystore() = FakeAndroidKeyStore.install()

    @After
    fun stop() {
        models.forEach { end(it) }
        pcs.forEach { it.close() }
    }

    private fun pc(name: String = "PC-A") = RealPc.start(name).also { pcs += it }

    /** a start of the app: what is stored is read again, as after the process was ended */
    private fun startApp(): AppViewModel = AppViewModel(app).also { models += it }

    /** the process ends: nothing of it goes on */
    private fun end(vm: AppViewModel) {
        val clear = androidx.lifecycle.ViewModel::class.java.declaredMethods.first { it.name.startsWith("clear") && it.parameterCount == 0 }
        clear.isAccessible = true
        clear.invoke(vm)
    }

    private fun idle() = shadowOf(Looper.getMainLooper()).idle()

    private fun until(what: String, ms: Long = 8_000, check: () -> Boolean) {
        val end = System.currentTimeMillis() + ms
        while (System.currentTimeMillis() < end) {
            idle()
            if (check()) return
            Thread.sleep(15)
        }
        throw AssertionError("not reached: $what; ${models.lastOrNull()?.state?.value?.let { "link=${it.link?.pcName} notice=${it.notice?.problem} hello=${it.hello != null} queue=${it.queue.map { q -> "${q.text} sent=${q.sent} failed=${q.failed} sending=${q.sending}" }} waiting=${it.lines.map { l -> l.waiting }} screen=${it.screen}" }} PCs=${pcs.map { it.tell("log").take(300) }}")
    }

    /** this much of the app's own time passes (its retry every half minute) */
    private fun pass(seconds: Long) {
        shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(seconds))
        repeat(30) { idle(); Thread.sleep(15) }
    }

    private fun pair(pc: RealPc, name: String = "PC-A"): Link = runBlocking {
        val r = StarkApi(listOf("127.0.0.1"), pc.port, pc.fingerprint, null).pair(pc.tell("code"), "Test phone")
        Link(name, listOf("127.0.0.1"), pc.port, pc.fingerprint, r.deviceId, r.token)
    }

    private fun paired(pc: RealPc, name: String = "PC-A"): Link = pair(pc, name).also { LinkStore(app).save(it) }

    @Suppress("UNCHECKED_CAST")
    private fun change(vm: AppViewModel, f: (UiState) -> UiState) {
        val field = AppViewModel::class.java.getDeclaredField("_state").apply { isAccessible = true }
        (field.get(vm) as MutableStateFlow<UiState>).let { it.value = f(it.value) }
    }

    private fun home(vm: AppViewModel) = until("home") { vm.state.value.workspaces != null && vm.state.value.deadlines != null && !vm.state.value.busy }

    private fun newChat(vm: AppViewModel) = vm.newChat(vm.state.value.workspaces!!.first())

    private val info get() = pcs.last().let { PairingInfo("PC-A", listOf("127.0.0.1"), it.port, it.fingerprint, it.code) }

    // ---- 1-4 pairing

    @Test
    fun s01_pairingWithTheCodeLoadsThePc() {
        val pc = pc()
        val vm = startApp()
        change(vm) { it.copy(scanned = info) }
        vm.confirmPairing()
        home(vm)
        assertEquals(Screen.Home, vm.state.value.screen)
        assertEquals("PC-A", vm.state.value.link?.pcName)
        assertEquals(listOf("PC-A Briefe", "PC-A Steuer"), vm.state.value.workspaces?.map { it.name })
        assertEquals(0, pc.questions.size)
    }

    @Test
    fun s02_wrongUsedAndExpiredCodes() {
        val pc = pc()
        val vm = startApp()
        fun scan(code: String): Problem? {
            change(vm) { it.copy(scanned = info.copy(code = code), notice = null) }
            vm.confirmPairing()
            until("answer") { vm.state.value.notice != null || vm.state.value.link != null }
            return vm.state.value.notice?.problem
        }
        assertEquals(Problem.WRONG_CODE, scan("x".repeat(22)))
        val code = pc.tell("code")
        pc.tell("expire")
        assertEquals(Problem.CODE_CLOSED, scan(code))
        assertEquals(Screen.Pair, vm.state.value.screen)
        assertNull(vm.state.value.link)
        assertNull("the code is asked for again", vm.state.value.scanned)
    }

    @Test
    fun s03_theSamePcAgainKeepsItsWaitingQuestions() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        pc.tell("offline/on")
        newChat(vm)
        vm.ask("Wartet")
        until("waits") { vm.state.value.queue.size == 1 }
        val port = pc.tell("offline/off").toInt()
        change(vm) { it.copy(scanned = info.copy(port = port, code = pc.tell("code"))) }
        vm.confirmPairing()
        until("sent once") { pc.questions == listOf("Wartet") && vm.state.value.queue.isEmpty() }
    }

    @Test
    fun s04_anotherDeviceAtTheAddressGetsNothingAndThePairingStays() {
        val pc = pc()
        val other = pc("PC-B")
        LinkStore(app).save(pair(pc).copy(port = other.port))
        val vm = startApp()
        until("notice") { vm.state.value.notice?.problem == Problem.WRONG_PC }
        assertNotNull(vm.state.value.link)
        assertEquals(0, other.questions.size)
    }

    // ---- 5-9 roles

    @Test
    fun s05_aPhoneThatMayOnlyAsk() {
        val pc = pc()
        val link = paired(pc)
        pc.tell("level/${link.deviceId}/ask")
        val vm = startApp()
        home(vm)
        assertFalse(vm.state.value.canSend)
        var cleaned = false
        vm.upload(vm.state.value.workspaces!!.first(), "a.pdf", "abc".toRequestBody("application/pdf".toMediaType())) { cleaned = true }
        until("refused") { vm.state.value.notice?.problem == Problem.NOT_ALLOWED && cleaned }
        vm.setDone(vm.state.value.deadlines!!.first(), true)
        until("done refused") { !vm.state.value.busy && vm.state.value.notice?.problem == Problem.NOT_ALLOWED }
        assertFalse(vm.state.value.deadlines!!.first().done)
        assertEquals(0, pc.uploads.size + pc.done)
        newChat(vm)
        vm.ask("Darf ich fragen?")
        until("answer") { vm.state.value.answeringFor == null && vm.state.value.lines.size == 2 }
        assertEquals(1, pc.questions.size)
    }

    @Test
    fun s06_aPhoneThatMayWorkSendsAFileOnceWithItsName() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        val name = "\u0646\u0627\u0645\u0647 äöü \u624B\u7D19 \"1\".pdf"
        vm.upload(vm.state.value.workspaces!!.first(), name, "abc".toRequestBody("application/pdf".toMediaType()))
        until("sent") { vm.state.value.info?.text == R.string.uploaded }
        val up = pc.uploads.single()
        println("upload name: ${up["name"]} star: ${up["star"]}")
        assertTrue("$up", up.toString().contains("\u0646\u0627\u0645\u0647") && up.toString().contains("\u624B\u7D19"))
        vm.setDone(vm.state.value.deadlines!!.first(), true)
        until("done") { vm.state.value.deadlines!!.first().done && pc.done == 1 }
    }

    @Test
    fun s07_aPhoneThatMayManageBacksUpAndGoesOffline() {
        val pc = pc()
        val link = paired(pc)
        pc.tell("level/${link.deviceId}/manage")
        val vm = startApp()
        home(vm)
        assertTrue(vm.state.value.canManage)
        vm.runAction("backup-now")
        until("backup") { vm.state.value.info?.text == R.string.action_backup_done }
        vm.dismissInfo()
        vm.runAction("go-offline")
        until("accepted") { vm.state.value.info != null && vm.state.value.actionRunning == null }
        Thread.sleep(500)
        vm.refreshAll()
        until("gone") { vm.state.value.notice?.problem == Problem.UNREACHABLE }
        assertNotNull("the pairing stays", vm.state.value.link)
        assertNull(vm.state.value.hello)
    }

    @Test
    fun s08_aRoleThatChangesOnThePcArrives() {
        val pc = pc()
        val link = paired(pc)
        val vm = startApp()
        home(vm)
        assertTrue(vm.state.value.canSend)
        pc.tell("level/${link.deviceId}/ask")
        vm.refreshPc()
        until("ask only") { !vm.state.value.canSend && !vm.state.value.busy }
        pc.tell("level/${link.deviceId}/manage")
        vm.refreshAll()
        until("manage") { vm.state.value.canManage }
    }

    @Test
    fun s09_aPhoneRemovedOnThePcForgetsItAndNothingElse() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        val link = paired(a)
        val vm = startApp()
        home(vm)
        a.tell("remove/${link.deviceId}")
        vm.refreshAll()
        until("the other PC") { vm.state.value.link?.pcName == "PC-B" && vm.state.value.workspaces?.first()?.name == "PC-B Briefe" }
        assertEquals(listOf("PC-B"), LinkStore(app).all().map { it.pcName })
    }

    // ---- 10-20 questions

    @Test
    fun s10_anAnswerStreamsAndIsThereOnce() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        newChat(vm)
        val text = "\u0645\u0647\u0644\u062A \u06A9\u06CC \u0627\u0633\u062A\u061F 📨 Wann?"
        assertTrue(vm.ask(text))
        until("answer") { vm.state.value.answeringFor == null && vm.state.value.lines.lastOrNull()?.text?.contains("Wort5") == true }
        assertEquals(listOf(text), pc.questions)
        assertEquals(2, vm.state.value.lines.size)
        assertEquals("the question is said as it was", text, vm.state.value.lines.first().text)
    }

    @Test
    fun s11_aConnectionThatBreaksInTheAnswerIsNotAskedAgain() {
        val pc = pc()
        paired(pc)
        pc.tell("answer/200/20")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Lang")
        until("streams") { vm.state.value.lines.lastOrNull()?.text?.contains("Wort3") == true }
        pc.tell("cut")
        until("ended") { vm.state.value.answeringFor == null }
        pass(31); pass(31)
        assertEquals(listOf("Lang"), pc.questions)
    }

    @Test
    fun s12_aQuestionWaitsAndIsSentOnce() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        val port = pc.port
        pc.tell("offline/on")
        newChat(vm)
        vm.ask("Wartet")
        until("waits") { vm.state.value.queue.size == 1 && vm.state.value.info?.text == R.string.queue_saved }
        assertEquals(Screen.Home, vm.state.value.screen)
        pass(31)
        assertEquals(0, pc.questions.size)
        assertEquals("the PC keeps its port", port, pc.tell("offline/off").toInt())
        pass(31); pass(31)
        until("sent") { vm.state.value.queue.isEmpty() && vm.state.value.answered.size == 1 }
        assertNull("whole", vm.state.value.answered.single().status)
        pass(31); pass(31)
        assertEquals(listOf("Wartet"), pc.questions)
    }

    @Test
    fun s13_aPcThatIsStillStartingIsWaitedFor() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        pc.tell("engine/off")
        waiting(vm, "Wartet")
        vm.sendAgain("q-Wartet")
        pass(31); pass(31)
        assertEquals("not given up", listOf(false), vm.state.value.queue.map { it.failed })
        pc.tell("engine/on")
        pass(31); pass(31)
        until("sent") { vm.state.value.queue.isEmpty() && pc.questions == listOf("Wartet") }
    }

    @Test
    fun s14_nobodySignedInIsWaitedForQuietly() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        pc.tell("account/out")
        waiting(vm, "Wartet")
        vm.sendAgain("q-Wartet")
        pass(31)
        vm.dismissNotice()
        pass(31); pass(31)
        assertEquals("not given up", listOf(false), vm.state.value.queue.map { it.failed })
        assertNull("no notice every half minute", vm.state.value.notice)
        pc.tell("account/in")
        pass(31); pass(31)
        until("sent") { vm.state.value.queue.isEmpty() && pc.questions == listOf("Wartet") }
    }

    private fun waiting(vm: AppViewModel, text: String, pcId: String = vm.state.value.link!!.id, workspace: Int = 1, sending: Boolean = false) {
        QuestionQueue.of(app).add(QueuedQuestion("q-$text", pcId, workspace, "Briefe", text = text, sending = sending))
        change(vm) { it.copy(queue = QuestionQueue.of(app).forPc(pcId)) }
    }

    @Test
    fun s15_theProcessEndsWhileAQuestionWaits() {
        val pc = pc()
        paired(pc)
        val first = startApp()
        home(first)
        pc.tell("offline/on")
        newChat(first)
        first.ask("Wartet")
        until("waits") { first.state.value.queue.size == 1 }
        end(first)
        pc.tell("offline/off")
        val second = startApp()
        until("sent by the next start") { pc.questions == listOf("Wartet") && second.state.value.queue.isEmpty() }
        pass(31)
        assertEquals(1, pc.questions.size)
    }

    @Test
    fun s16_theProcessEndsWhileAQuestionIsSent() {
        val pc = pc()
        val link = paired(pc)
        QuestionQueue.of(app).add(QueuedQuestion("q", link.id, 1, "Briefe", text = "Unterwegs", sending = true))
        val vm = startApp()
        home(vm)
        pass(31); pass(31)
        assertEquals("never on its own", 0, pc.questions.size)
        assertTrue(vm.state.value.queue.single().interrupted)
        vm.sendAgain("q")
        until("once, by hand") { pc.questions == listOf("Unterwegs") && vm.state.value.queue.isEmpty() }
    }

    @Test
    fun s17_aWorkspaceThatIsGoneEndsItsQuestionAndTheNextGoesOn() {
        val pc = pc()
        val link = paired(pc)
        val queue = QuestionQueue.of(app)
        queue.add(QueuedQuestion("a", link.id, 2, "Steuer", text = "Erste"))
        queue.add(QueuedQuestion("b", link.id, 1, "Briefe", text = "Zweite"))
        pc.tell("drop/2")
        val vm = startApp()
        until("second") { pc.questions == listOf("Zweite") && vm.state.value.queue.map { it.id to it.failed } == listOf("a" to true) }
    }

    @Test
    fun s18_theTwentyFirstQuestionIsBackInTheField() {
        val pc = pc()
        val link = paired(pc)
        val vm = startApp()
        home(vm)
        repeat(QuestionQueue.MAX) { QuestionQueue.of(app).add(QueuedQuestion("q$it", link.id, 1, text = "F$it", failed = true)) }
        pc.tell("offline/on")
        newChat(vm)
        vm.ask("Nummer 21")
        until("why") { vm.state.value.notice?.text == R.string.queue_full }
        assertEquals("Nummer 21", vm.state.value.draft)
        assertTrue("the chat is as it was", vm.state.value.lines.isEmpty())
    }

    @Test
    fun s19_stopEndsTheAnswer() {
        val pc = pc()
        paired(pc)
        pc.tell("answer/300/20")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Lang")
        until("streams") { vm.state.value.lines.lastOrNull()?.text?.contains("Wort2") == true }
        vm.stop()
        until("stopped") { vm.state.value.answeringFor == null }
        assertNull("no error", vm.state.value.notice)
        assertTrue("nothing waits", vm.state.value.queue.isEmpty())
        Thread.sleep(300)
        assertEquals(1, pc.questions.size)
    }

    @Test
    fun s20_twoQuestionsAtOnceTheSecondIsNotLost() {
        val pc = pc()
        paired(pc)
        pc.tell("answer/30/20")
        val vm = startApp()
        home(vm)
        newChat(vm)
        assertTrue(vm.ask("Erste"))
        assertFalse("the field keeps it", vm.ask("Zweite"))
        until("answer") { vm.state.value.answeringFor == null && pc.questions == listOf("Erste") }
    }

    @Test
    fun s21_anAnswerGoesOnWhenItsChatIsLeft() {
        val pc = pc()
        paired(pc)
        pc.tell("answer/20/20")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Lang")
        until("streams") { (vm.state.value.screen as? Screen.Chat)?.chatId != null }
        vm.back()
        newChat(vm)
        until("ended") { vm.state.value.answeringFor == null }
        assertTrue("not in the other chat", vm.state.value.lines.isEmpty())
        vm.back()
        until("in the list") { vm.state.value.recent.any { it.chat.title == "Lang" } }
        vm.openChat(vm.state.value.workspaces!!.first(), vm.state.value.recent.first().chat)
        until("whole") { vm.state.value.lines.lastOrNull()?.text?.contains("Wort20") == true }
        vm.deleteChat(vm.state.value.workspaces!!.first(), vm.state.value.recent.first().chat)
        until("deleted") { vm.state.value.recent.isEmpty() && !vm.state.value.busy }
    }

    // ---- 22-27 two PCs

    @Test
    fun s22_theDataOfThePcBeforeDoesNotArriveInTheNext() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        paired(a)
        a.tell("delay/900")
        val vm = startApp()
        idle()
        Thread.sleep(200)
        vm.switchPc(b.fingerprint)
        home(vm)
        repeat(160) { idle(); Thread.sleep(20) }        // the late answers of the PC before
        assertEquals("PC-B", vm.state.value.link?.pcName)
        assertEquals(listOf("PC-B Briefe", "PC-B Steuer"), vm.state.value.workspaces?.map { it.name })
        assertEquals("PC-B Finanzamt", vm.state.value.deadlines?.single()?.sender)
        assertEquals("PC-B.pdf", vm.state.value.home?.recent?.single()?.filename)
    }

    @Test
    fun s23_aLateNotPairedOfThePcBeforeKeepsTheNext() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        val link = paired(a)
        val vm = startApp()
        home(vm)
        waiting(vm, "Fuer B", b.fingerprint)
        // the PC before says "not paired" after the switch
        a.tell("remove/${link.deviceId}")
        vm.refreshAll()
        vm.switchPc(b.fingerprint)
        repeat(100) { idle(); Thread.sleep(20) }
        assertTrue("PC-B is still paired", LinkStore(app).all().any { it.pcName == "PC-B" })
        assertEquals("PC-B", vm.state.value.link?.pcName)
        until("its question was not lost") { b.questions == listOf("Fuer B") }
    }

    @Test
    fun s24_switchingWhileAnAnswerComesInMixesNothing() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        paired(a)
        a.tell("answer/200/20")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("An A")
        until("streams") { vm.state.value.lines.lastOrNull()?.text?.contains("Wort2") == true }
        vm.switchPc(b.fingerprint)
        home(vm)
        repeat(50) { idle(); Thread.sleep(20) }
        assertNull(vm.state.value.answeringFor)
        assertTrue(vm.state.value.lines.isEmpty())
        newChat(vm)
        assertTrue("B can be asked at once", vm.ask("An B"))
        until("answer of B") { vm.state.value.answeringFor == null && b.questions == listOf("An B") }
        assertEquals(listOf("An A"), a.questions)
    }

    @Test
    fun s25_switchingWhileAWaitingQuestionIsSentDoesNotLeaveItStuck() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        val link = paired(a)
        a.tell("answer/300/20")
        QuestionQueue.of(app).add(QueuedQuestion("q", link.id, 1, "Briefe", text = "Unterwegs"))
        val vm = startApp()
        until("being sent") { vm.state.value.queueSending == "q" && a.questions.size == 1 }
        vm.switchPc(b.fingerprint)
        home(vm)
        vm.switchPc(a.fingerprint)
        home(vm)
        pass(31)
        assertEquals("never twice", listOf("Unterwegs"), a.questions)
        val q = vm.state.value.queue.singleOrNull()
        assertTrue("it says that it was interrupted and can be sent again: $q", q == null || (q.failed && q.interrupted))
    }

    @Test
    fun s26_theChoicesOfThePhoneOutliveASwitch() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        paired(a)
        val vm = startApp()
        home(vm)
        vm.setCalendar(CalendarChoice.PERSIAN)
        vm.setTheme("nord")
        vm.setAppLock(true)
        vm.setKnowledgeBase(true)
        vm.switchPc(b.fingerprint)
        home(vm)
        assertEquals(CalendarChoice.PERSIAN, vm.state.value.calendar)
        assertEquals("nord", vm.state.value.theme)
        assertTrue(vm.state.value.appLock && vm.state.value.useKnowledgeBase)
        vm.removePc(b.fingerprint)
        vm.removePc(a.fingerprint)
        assertEquals("after the last PC too", CalendarChoice.PERSIAN, vm.state.value.calendar)
        assertTrue(vm.state.value.useKnowledgeBase)
    }

    @Test
    fun s27_deadlinesOfAnUnpairedPcAreGoneFromTheWidget() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        assertEquals(1, AppPrefs(app).cachedDeadlines.size)
        vm.removePc(pc.fingerprint)
        assertTrue("the widget and the reminders know nothing of it", AppPrefs(app).cachedDeadlines.isEmpty())
    }

    @Test
    fun s28_deadlinesOfThePcBeforeAreGoneFromTheWidget() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        paired(a)
        val vm = startApp()
        home(vm)
        b.tell("offline/on")
        vm.switchPc(b.fingerprint)
        until("not there") { vm.state.value.notice?.problem == Problem.UNREACHABLE }
        assertTrue(AppPrefs(app).cachedDeadlines.none { it.sender == "PC-A Finanzamt" })
    }

    @Test
    fun s29_aNoticeOfAReadIsGoneWhenThePcAnswersAgain() {
        val pc = pc()
        paired(pc)
        pc.tell("offline/on")
        val vm = startApp()
        until("not there") { vm.state.value.notice == Notice(Problem.UNREACHABLE) }
        pc.tell("offline/off")
        vm.refreshAll()
        home(vm)
        assertNull(vm.state.value.notice)
        assertNotNull(vm.state.value.hello)
    }

    @Test
    fun s30_whatIsStoredOnThePhoneIsSealed() {
        val pc = pc()
        val link = paired(pc)
        QuestionQueue.of(app).add(QueuedQuestion("q", link.id, 1, text = "Geheime Frage", failed = true))
        val stored = listOf("link", "queue", "app").joinToString { n ->
            app.getSharedPreferences(n, 0).all.toString()
        }
        assertFalse(stored.contains(link.token))
        assertFalse(stored.contains("Geheime Frage"))
    }

    @Test
    fun s31_aQuestionThatWentOutWithoutAnAnswerDoesNotVanish() {
        val pc = pc()
        paired(pc)
        pc.tell("hold/on")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Angekommen?")
        until("the PC has it") { pc.questions == listOf("Angekommen?") }
        pc.tell("cut")
        until("broke") { vm.state.value.answeringFor == null && vm.state.value.queue.size == 1 }
        pc.tell("hold/off")
        pass(31); pass(31)
        assertEquals("never on its own", listOf("Angekommen?"), pc.questions)
        assertTrue("${vm.state.value.queue}", vm.state.value.queue.single().let { it.failed && it.interrupted })
    }

    @Test
    fun s32_aBrokenAnswerOfAKnownChatIsShownWhenThePcIsBack() {
        val pc = pc()
        paired(pc)
        pc.tell("answer/100/20")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Lang")
        until("streams") { vm.state.value.lines.lastOrNull()?.text?.contains("Wort3") == true }
        pc.tell("cut")
        until("broke") { vm.state.value.answeringFor == null }
        pass(31); pass(31)
        until("settled") { vm.state.value.queue.isEmpty() && vm.state.value.lines.lastOrNull()?.waiting == false }
        assertEquals("it does not look whole", "incomplete", vm.state.value.lines.last().status)
        assertEquals("nor on Home", listOf("incomplete"), vm.state.value.answered.map { it.status })
        assertEquals(listOf("Lang"), pc.questions)
    }

    @Test
    fun s33_uploadsGoOutOnAFreshConnectionToo() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        pc.tell("cut")
        vm.upload(vm.state.value.workspaces!!.first(), "a.pdf", "abc".toRequestBody("application/pdf".toMediaType()))
        until("sent") { vm.state.value.info?.text == R.string.uploaded }
        assertEquals(1, pc.uploads.size)
    }

    // ---- 34-43 the connection level of the PC

    @Test
    fun s34_everyPhoneReadsTheLevelAndItsRoleStaysItsOwn() {
        val pc = pc()
        val link = paired(pc)
        pc.tell("plevel/connected")
        for (role in listOf("ask", "work", "manage")) {
            pc.tell("level/${link.deviceId}/$role")
            val vm = startApp()
            home(vm)
            until("level at $role") { vm.state.value.networkLevel == NetworkLevel.CONNECTED }
            vm.refreshPc()
            until("read") { !vm.state.value.busy }
            assertEquals(role, vm.state.value.level)
            assertEquals(role == "manage", mayChoose(vm.state.value, NetworkLevel.CONFIDENTIAL))
            assertFalse(mayChoose(vm.state.value, NetworkLevel.CONNECTED) || mayChoose(vm.state.value, NetworkLevel.HOME))
        }
    }

    @Test
    fun s35_anOlderPcAndAnUnknownLevelClaimNothing() {
        val pc = pc()
        val link = paired(pc)
        pc.tell("level/${link.deviceId}/manage")
        for (said in listOf("none", "cosmic")) {
            pc.tell("plevel/$said")
            val vm = startApp()
            home(vm)
            assertNull(said, vm.state.value.networkLevel)
            assertNull(said, vm.state.value.knownLevel)
            assertTrue("its phone may still manage", vm.state.value.canManage)
        }
    }

    @Test
    fun s36_homeNetworkOnlyWorksAtHome() {
        val pc = pc()
        paired(pc)
        println("upload name levels on the PC: ${pc.tell("plevel/home")}")
        val vm = startApp()
        home(vm)
        until("home") { vm.state.value.networkLevel == NetworkLevel.HOME }
        newChat(vm)
        vm.ask("Geht es zu Hause?")
        until("answer") { vm.state.value.answeringFor == null && pc.questions == listOf("Geht es zu Hause?") }
    }

    @Test
    fun s37_toConfidentialTheAppKnowsOnlyThatItWasAccepted() {
        val pc = pc()
        val link = paired(pc)
        pc.tell("level/${link.deviceId}/manage")
        pc.tell("plevel/connected")
        val vm = startApp()
        home(vm)
        until("level") { vm.state.value.knownLevel?.level == NetworkLevel.CONNECTED }
        vm.runAction("go-offline")
        until("accepted") { vm.state.value.info?.text == R.string.action_offline_started }
        assertNull("what was known is not true any more", vm.state.value.knownLevel)
        assertNull(AppPrefs(app).knownLevel(link.id))
        Thread.sleep(500)
        vm.refreshAll()
        until("not there") { vm.state.value.notice?.problem == Problem.UNREACHABLE }
        assertNull("Confidential is never concluded from silence", vm.state.value.knownLevel)
        assertNotNull(vm.state.value.link)
    }

    @Test
    fun s38_whatWasKnownLastStaysWithItsTimeAlsoAfterTheProcessEnded() {
        val pc = pc()
        val link = paired(pc)
        pc.tell("plevel/home")
        val vm = startApp()
        home(vm)
        until("level") { vm.state.value.knownLevel?.level == NetworkLevel.HOME }
        val known = vm.state.value.knownLevel!!
        assertTrue(System.currentTimeMillis() - known.at < 60_000)
        pc.tell("plevel/confidential")
        vm.refreshAll()
        until("not there") { vm.state.value.hello == null }
        assertNull("not its level now", vm.state.value.networkLevel)
        assertEquals(known, vm.state.value.knownLevel)
        end(vm)
        val next = startApp()
        until("not there") { next.state.value.notice?.problem == Problem.UNREACHABLE }
        assertEquals(known, next.state.value.knownLevel)
        next.removePc(link.id)
        assertNull("gone with the pairing", AppPrefs(app).knownLevel(link.id))
        assertNull(next.state.value.knownLevel)
    }

    @Test
    fun s39_questionsThroughEveryLevelAndBack() {
        val pc = pc()
        paired(pc)
        pc.tell("plevel/connected")
        val vm = startApp()
        home(vm)
        pc.tell("plevel/home")
        newChat(vm)
        vm.ask("Zu Hause")
        until("home") { vm.state.value.answeringFor == null && pc.questions == listOf("Zu Hause") }
        pc.tell("plevel/confidential")
        for (q in listOf("Erste", "Zweite")) {
            newChat(vm)
            vm.ask(q)
            until("waits $q") { vm.state.value.queue.any { it.text == q } && vm.state.value.answeringFor == null }
        }
        pass(31); pass(31)
        assertEquals(listOf(false, false), vm.state.value.queue.map { it.failed || it.sent })
        pc.tell("plevel/home")
        pass(31); pass(31); pass(31)
        until("sent once, in order") { pc.questions == listOf("Zu Hause", "Erste", "Zweite") && vm.state.value.queue.isEmpty() }
        pc.tell("plevel/connected")
        pass(31); pass(31)
        assertEquals(3, pc.questions.size)
    }

    @Test
    fun s40_theLevelOfOnePcIsNotShownForAnother() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        paired(a)
        a.tell("plevel/home")
        val vm = startApp()
        home(vm)
        until("level of A") { vm.state.value.networkLevel == NetworkLevel.HOME }
        vm.switchPc(b.fingerprint)
        assertNull(vm.state.value.networkLevel)
        assertNull(vm.state.value.knownLevel)
        home(vm)
        assertNull("B is older and says none", vm.state.value.networkLevel)
        vm.switchPc(a.fingerprint)
        assertEquals(NetworkLevel.HOME, vm.state.value.knownLevel?.level)
    }

    @Test
    fun s41_aLevelThatBecomesStricterOnThePcArrives() {
        val pc = pc()
        paired(pc)
        pc.tell("plevel/connected")
        val vm = startApp()
        home(vm)
        until("connected") { vm.state.value.networkLevel == NetworkLevel.CONNECTED }
        pc.tell("plevel/home")
        vm.refreshPc()
        until("home") { vm.state.value.networkLevel == NetworkLevel.HOME }
        assertEquals(NetworkLevel.HOME, vm.state.value.knownLevel?.level)
    }
}
