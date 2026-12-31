package com.starkllm.app.pc

import android.app.Application
import android.os.Looper
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.AppViewModel
import com.starkllm.app.Notice
import com.starkllm.app.Reach
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.reach
import com.starkllm.app.watchConnection
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.data.Link
import com.starkllm.app.data.LinkStore
import com.starkllm.app.data.PairingInfo
import com.starkllm.app.data.Problem
import com.starkllm.app.data.QuestionQueue
import com.starkllm.app.data.QueuedQuestion
import com.starkllm.app.data.StarkApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okio.BufferedSink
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
import java.util.Locale
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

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
        pc.tell("level/${r.deviceId}/work")      // a new phone may only ask (#1113); these tests send documents too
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
        assertFalse("a new phone may only ask until the computer allows more (#1113)", vm.state.value.canSend)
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
    fun s02b_theComputerAsksFirstAndItsAnswerIsSaid() {
        val pc = pc()
        val vm = startApp()
        fun scan(answer: String): Problem? {
            pc.tell("pair/$answer")
            change(vm) { it.copy(scanned = info.copy(code = pc.tell("code")), notice = null) }
            vm.confirmPairing()
            until("answer") { vm.state.value.notice != null || vm.state.value.link != null }
            return vm.state.value.notice?.problem
        }
        assertEquals(Problem.PAIR_REFUSED, scan("refuse"))
        assertEquals(Problem.PAIR_TIMEOUT, scan("timeout"))
        assertNull("a refused phone is not paired", vm.state.value.link)
        assertEquals(Problem.PAIR_BUSY, scan("busy"))
        assertNotNull("another phone is being paired: the code stays for another try", vm.state.value.scanned)
        // the computer showed six digits for each try: the phone sent its nonce (the digits themselves: PairAllowTest)
        assertEquals(3, Regex("\"match\":\"[0-9]{6}\"").findAll(pc.tell("asked")).count())
        assertNull(vm.state.value.pairMatch)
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

    @Test
    fun s09b_aPhoneRemovedWhileTheAppIsOpenIsToldAtTheNextQuietCheck() {
        // 2.10 phone test: the open app said only "Not reachable"; the clear text came after reopening it twice
        val a = pc("PC-A")
        val link = paired(a)
        val vm = startApp()
        home(vm)
        a.tell("remove/${link.deviceId}")
        runBlocking { vm.recheck() }
        until("the removal said") { vm.state.value.notice?.problem == Problem.UNPAIRED }
        assertNull("the pairing is forgotten", vm.state.value.link)
        assertEquals(emptyList<String>(), LinkStore(app).all().map { it.pcName })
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
        // #572: the new chat stays open and shows the question as waiting (it closed, and Home showed)
        val open = vm.state.value.screen as Screen.Chat
        assertEquals(listOf(vm.state.value.queue.single().id), open.kept)
        pass(31)
        assertEquals(0, pc.questions.size)
        assertEquals("the PC keeps its port", port, pc.tell("offline/off").toInt())
        pass(31); pass(31)
        until("sent") { vm.state.value.queue.isEmpty() && vm.state.value.answered.size == 1 }
        assertNull("whole", vm.state.value.answered.single().status)
        // the chat on the screen became the chat of the answer
        val now = vm.state.value.screen as Screen.Chat
        assertEquals(open.nonce, now.nonce)
        assertEquals(vm.state.value.answered.single().chatId, now.chatId)
        assertTrue(now.kept.isEmpty())
        pass(31); pass(31)
        assertEquals(listOf("Wartet"), pc.questions)
    }

    private val chatsAsked get() = pcs.last().asked.map { it.getValue("message").jsonPrimitive.content to it.getValue("chat").jsonPrimitive.content.toInt() }

    /** the PC is there again: the app sees it at its next try */
    private fun back(vm: AppViewModel, pc: RealPc) {
        pc.tell("offline/off")
        pass(31); pass(31)
        until("all sent") { vm.state.value.queueSending == null && vm.state.value.queue.none { !it.failed } }
    }

    private fun askOffline(vm: AppViewModel, vararg texts: String) = texts.forEach { text ->
        val before = vm.state.value.queue.size
        assertTrue(vm.ask(text))
        until("$text waits") { vm.state.value.queue.size == before + 1 && vm.state.value.answeringFor == null }
    }

    @Test
    fun s44_questionsOfOneNewChatGoIntoOneChat() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        pc.tell("offline/on")
        newChat(vm)
        askOffline(vm, "Eins", "Zwei", "Drei")
        // the new chat stays open and shows all three as waiting
        val open = vm.state.value.screen as Screen.Chat
        assertNull(open.chatId)
        assertEquals(vm.state.value.queue.map { it.id }, open.kept)
        // another new chat stays a chat of its own
        newChat(vm)
        assertTrue((vm.state.value.screen as Screen.Chat).kept.isEmpty())
        askOffline(vm, "Anders", "Auch anders")
        back(vm, pc)
        assertEquals(listOf("Eins", "Zwei", "Drei", "Anders", "Auch anders"), pc.questions)
        val chats = chatsAsked.map { it.second }
        assertEquals("two new chats are two chats on the PC: $chats", listOf(chats[0], chats[0], chats[0], chats[3], chats[3]), chats)
        assertTrue(chats[0] != chats[3])
        // the open one shows its questions with their answers
        val now = vm.state.value.screen as Screen.Chat
        assertEquals(chats[3], now.chatId)
        until("shown") { vm.state.value.lines.filter { it.role == "user" }.map { it.text } == listOf("Anders", "Auch anders") }
        assertTrue(now.kept.isEmpty())
    }

    @Test
    fun s45_theQuestionsStayTogetherAfterTheAppEnded() {
        val pc = pc()
        paired(pc)
        val first = startApp()
        home(first)
        pc.tell("offline/on")
        newChat(first)
        askOffline(first, "Eins", "Zwei")
        end(first)
        pc.tell("offline/off")
        val vm = startApp()
        home(vm)
        until("sent") { vm.state.value.queue.isEmpty() && vm.state.value.queueSending == null && pc.questions.size == 2 }
        assertEquals(1, chatsAsked.map { it.second }.distinct().size)
    }

    @Test
    fun s46_theFirstOneCancelledTheNextMakesTheChatAndAFailedOneFollows() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        pc.tell("offline/on")
        newChat(vm)
        askOffline(vm, "Weg", "Fehler", "Zwei", "Drei")
        vm.cancelQueued(vm.state.value.queue.first { it.text == "Weg" }.id)
        // one the PC refused before
        val failed = vm.state.value.queue.first { it.text == "Fehler" }.id
        QuestionQueue.of(app).markFailed(failed)
        change(vm) { it.copy(queue = QuestionQueue.of(app).forPc(it.link!!.id)) }
        back(vm, pc)
        assertEquals(listOf("Zwei", "Drei"), pc.questions)
        vm.sendAgain(failed)
        until("sent again") { pc.questions == listOf("Zwei", "Drei", "Fehler") && vm.state.value.queue.isEmpty() }
        assertEquals("all in one chat: $chatsAsked", 1, chatsAsked.map { it.second }.distinct().size)
    }

    @Test
    fun s47_aQuestionAskedDirectlyTakesTheWaitingOnesWithIt() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        pc.tell("offline/on")
        newChat(vm)
        askOffline(vm, "Wartet")
        pc.tell("offline/off")
        // the PC is back, the app has not looked for it yet: the next question goes out at once
        assertTrue(vm.ask("Direkt"))
        until("direct") { pc.questions.firstOrNull() == "Direkt" && vm.state.value.answeringFor == null }
        val chat = (vm.state.value.screen as Screen.Chat).chatId
        assertNotNull(chat)
        assertEquals("the waiting one knows its chat", listOf(chat), vm.state.value.queue.map { it.chatId }.ifEmpty { listOf(chat) })
        pass(31); pass(31)
        until("sent") { vm.state.value.queue.isEmpty() && pc.questions == listOf("Direkt", "Wartet") }
        assertEquals(listOf(chat, chat), chatsAsked.map { it.second })
    }

    @Test
    fun s48_askedWhileTheFirstOneIsOnItsWayWithoutANumber() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        pc.tell("offline/on")
        newChat(vm)
        askOffline(vm, "Eins")
        pc.tell("hold/on")
        pc.tell("offline/off")
        pass(31); pass(31)
        until("on its way") { vm.state.value.queueSending != null && pc.questions == listOf("Eins") }
        assertTrue(vm.ask("Zwei"))
        assertEquals("it waits behind the first", listOf("Eins", "Zwei"), vm.state.value.queue.map { it.text })
        assertNull(vm.state.value.answeringFor)
        Thread.sleep(200)
        assertEquals(listOf("Eins"), pc.questions)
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
        // the PC was told, with the id of this question and this phone in front of it
        assertEquals(listOf(pc.asked.single().getValue("request_id").jsonPrimitive.content), pc.stops)
        assertTrue(pc.stops.single().startsWith("phone:"))
        assertEquals("saved as stopped, not as a broken connection", "stopped", pc.lastAnswer?.second)
        assertEquals("the chat says so too", "stopped", vm.state.value.lines.last().status)
        assertTrue(vm.state.value.lines.last().text.contains("Wort2"))
    }

    @Test
    fun s39_stopWithAPcUpTo283EndsTheAnswerAsBefore() {
        val pc = pc()
        paired(pc)
        pc.tell("old")
        pc.tell("answer/300/20")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Lang")
        until("streams") { vm.state.value.lines.lastOrNull()?.text?.contains("Wort2") == true }
        vm.stop()
        until("stopped") { vm.state.value.answeringFor == null }
        until("the PC saw the closed connection") { pc.lastAnswer?.second == "incomplete" }
        assertNull("no error", vm.state.value.notice)
        assertTrue("nothing waits", vm.state.value.queue.isEmpty())
        assertTrue("the old PC was not told", pc.stops.isEmpty())
        assertFalse(vm.state.value.lines.last().streaming)
        assertTrue(vm.state.value.lines.last().text.contains("Wort2"))
    }

    @Test
    fun s40_stopBeforeTheFirstWordClosesAtOnceAndThePcIsTold() {
        val pc = pc()
        paired(pc)
        pc.tell("hold/on")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Lang")
        until("asked") { pc.questions.size == 1 }
        vm.stop()
        until("stopped", 1_000) { vm.state.value.answeringFor == null }
        until("told") { pc.stops == listOf(pc.asked.single().getValue("request_id").jsonPrimitive.content) }
        assertNull("no error", vm.state.value.notice)
        assertTrue("nothing waits", vm.state.value.queue.isEmpty())
    }

    /** a document that waits in the middle until it may go on */
    private class SlowFile(private val goOn: CountDownLatch) : RequestBody() {
        private val half = ByteArray(200_000)
        override fun contentType() = "application/pdf".toMediaType()
        override fun contentLength() = 2L * half.size
        override fun writeTo(sink: BufferedSink) {
            sink.write(half)
            sink.flush()
            goOn.await(8, TimeUnit.SECONDS)
            sink.write(half)
        }
    }

    @Test
    fun s41_aDocumentOnItsWayCanBeCancelled() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        val goOn = CountDownLatch(1)
        var done = 0
        vm.upload(vm.state.value.workspaces!!.first(), "brief.pdf", SlowFile(goOn)) { done++ }
        assertTrue(vm.state.value.uploading)
        until("half of it is out") { (vm.state.value.uploadPart ?: 0f) in 0.4f..0.6f }
        vm.cancelUpload()
        goOn.countDown()
        until("cancelled") { !vm.state.value.uploading }
        assertNull(vm.state.value.uploadPart)
        assertNull("nothing says that it was sent", vm.state.value.info)
        assertNull("and it is no error", vm.state.value.notice)
        assertEquals("the photo can be deleted", 1, done)
        // the next one goes through, and it is the only one the PC got: the connection of the first was closed by Cancel
        vm.upload(vm.state.value.workspaces!!.first(), "zwei.pdf", ByteArray(100_000).toRequestBody("application/pdf".toMediaType())) { done++ }
        until("sent") { !vm.state.value.uploading }
        assertEquals(R.string.uploaded, vm.state.value.info?.text)
        assertEquals("the PC got only the second", listOf("zwei.pdf"), pc.uploads.map { it.getValue("name").jsonPrimitive.content })
        assertEquals(2, done)
    }

    @Test
    fun s42_twoDocumentsGoOneAfterTheOtherAndCancelMeansBoth() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        val ws = vm.state.value.workspaces!!.first()
        val goOn = CountDownLatch(1)
        var done = 0
        vm.upload(ws, "eins.pdf", SlowFile(goOn)) { done++ }
        vm.upload(ws, "zwei.pdf", ByteArray(10).toRequestBody("application/pdf".toMediaType())) { done++ }
        until("half of the first is out") { (vm.state.value.uploadPart ?: 0f) in 0.4f..0.6f }
        assertEquals("the second waits", 0, pc.uploads.size)
        vm.cancelUpload()
        goOn.countDown()
        until("cancelled") { !vm.state.value.uploading && done == 2 }
        // a third one after Cancel: once it arrived, anything of the two before would have arrived first
        vm.upload(ws, "drei.pdf", ByteArray(10).toRequestBody("application/pdf".toMediaType())) { done++ }
        until("sent") { !vm.state.value.uploading && done == 3 }
        assertEquals("the PC got only the third", listOf("drei.pdf"), pc.uploads.map { it.getValue("name").jsonPrimitive.content })
    }

    @Test
    fun s43_pairingWithThePastedLink() {
        val pc = pc()
        val vm = startApp()
        vm.scanned("no link")
        assertTrue(vm.state.value.notice?.notACode == true)
        vm.scanned("From the PC:\nstarkllm://pair?v=1&n=PC-A&a=192.168.0.47&p=${pc.port}&f=${pc.fingerprint}&c=${pc.code}\n")
        assertEquals(pc.code, vm.state.value.scanned?.code)
        assertNull(vm.state.value.notice)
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

    @Test
    fun s34_aStartWithoutThePcStillAsksInTheWorkspaceUsedLast() {
        val pc = pc()
        paired(pc)
        val first = startApp()
        home(first)
        first.setWorkspace(first.state.value.workspaces!!.last().id)
        end(first)
        pc.tell("offline/on")
        // #668: a cold start without the PC; New chat opened an empty list of workspaces, Deadlines stayed at Loading
        val vm = startApp()
        until("not reachable") { vm.state.value.notice?.problem == Problem.UNREACHABLE && !vm.state.value.busy }
        assertEquals(listOf("PC-A Briefe", "PC-A Steuer"), vm.state.value.workspaces?.map { it.name })
        assertTrue(vm.state.value.workspacesKept)
        assertTrue(vm.state.value.deadlinesKept)
        assertEquals(listOf("PC-A Finanzamt"), vm.state.value.deadlines?.map { it.sender })
        vm.startNewChat()
        assertEquals("PC-A Steuer", (vm.state.value.screen as Screen.Chat).workspace.name)
        vm.ask("Ohne PC gefragt")
        until("waits") { vm.state.value.queue.size == 1 && vm.state.value.info?.text == R.string.queue_saved }
        assertEquals(0, pc.questions.size)
        pc.tell("offline/off")
        pass(31); pass(31)
        until("sent") { pc.questions == listOf("Ohne PC gefragt") && vm.state.value.queue.isEmpty() }
        assertFalse("read from the PC again", vm.state.value.workspacesKept || vm.state.value.deadlinesKept)
    }

    @Test
    fun s35_anOpenAppNoticesByItselfThatThePcIsGoneAndBack() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        val scope = kotlinx.coroutines.MainScope()
        val watch = scope.launch { vm.watchConnection() }
        idle()
        pc.tell("offline/on")
        pass(31)
        until("not reachable without a touch") { vm.state.value.reach == Reach.UNREACHABLE }
        assertNull("a check nobody asked for shows no notice", vm.state.value.notice)
        pc.tell("offline/off")
        pass(31)
        until("connected again without a touch") { vm.state.value.reach == Reach.CONNECTED && !vm.state.value.busy }
        // in the background the watch is cancelled: nothing is asked
        watch.cancel()
        pc.tell("offline/on")
        pass(700)
        assertEquals(Reach.CONNECTED, vm.state.value.reach)
    }

    @Test
    fun s36_nothingKeptButAWorkspaceChosenEarlierTheQuestionWaitsForIt() {
        val pc = pc()
        val link = paired(pc)
        val first = startApp()
        home(first)
        val chosen = first.state.value.workspaces!!.last()
        first.setWorkspace(chosen.id)
        end(first)
        // as after an update from a version that kept no workspaces (2.8.1)
        AppPrefs(app).forgetWorkspaces(link.id)
        pc.tell("offline/on")
        val vm = startApp()
        until("not reachable") { vm.state.value.notice?.problem == Problem.UNREACHABLE && !vm.state.value.busy }
        assertNull(vm.state.value.workspaces)
        vm.startNewChat()
        assertEquals(chosen.id, (vm.state.value.screen as Screen.Chat).workspace.id)
        vm.ask("Vor dem ersten Lesen gefragt")
        until("waits") { vm.state.value.queue.size == 1 && vm.state.value.info?.text == R.string.queue_saved }
        assertEquals(0, pc.questions.size)
        pc.tell("offline/off")
        pass(31); pass(31)
        until("sent once") { pc.questions == listOf("Vor dem ersten Lesen gefragt") && vm.state.value.queue.isEmpty() }
        assertEquals("in the workspace chosen earlier", "${chosen.id}", pc.asked.single().getValue("workspace").jsonPrimitive.content)
        assertEquals("the chat has its name now", chosen.name, (vm.state.value.screen as Screen.Chat).workspace.name)
    }

    @Test
    fun s37_nothingKeptAndNothingChosenTheAppDoesNotGuessAWorkspace() {
        val pc = pc()
        paired(pc)
        pc.tell("offline/on")
        val vm = startApp()
        until("not reachable") { vm.state.value.notice?.problem == Problem.UNREACHABLE && !vm.state.value.busy }
        vm.startNewChat()
        assertEquals(Screen.Workspaces, vm.state.value.screen)
    }

    // ---- 38 dictation

    /** Persian spoken on a German phone was written down as German words: the app forced its own language on the recording */
    @Test
    fun s38_persianSpokenOnAGermanPhoneIsWrittenInPersian() {
        val before = Locale.getDefault()
        Locale.setDefault(Locale.GERMANY)
        // German first, Persian second in Android's list of languages; the configuration is the live one
        val phone = android.content.res.Resources.getSystem().configuration
        val locales = phone.locales
        phone.setLocales(android.os.LocaleList.forLanguageTags("de-DE,fa-IR"))
        try {
            val pc = pc()
            paired(pc)
            val vm = startApp()
            home(vm)
            vm.transcribe(ByteArray(2000) { 1 }, "dictation.ogg", "audio/ogg")
            until("written down") { vm.state.value.dictated != null }
            assertEquals("\u0633\u0644\u0627\u0645 \u0686\u0637\u0648\u0631\u06cc", vm.state.value.dictated)
            val sent = pc.dictations.single()
            assertNull("no forced language", sent["language"])
            assertEquals("auto", sent.getValue("languages").jsonPrimitive.content)
            assertEquals("de", sent.getValue("ui_language").jsonPrimitive.content)
            assertEquals("de,fa", sent.getValue("phone_languages").jsonPrimitive.content)
            // the PC was sure; "Change to German" is there all the same until "Keep"
            assertEquals(true, vm.state.value.dictation?.offersOther)
            vm.dictation.keep()
            assertEquals(false, vm.state.value.dictation?.offersOther)
        } finally {
            phone.setLocales(locales)
            Locale.setDefault(before)
        }
    }

    @Test
    fun s49_thePassagesOfAnAnswerComeWithItAndAreNotStored() {
        val pc = pc()
        paired(pc)
        val saved = """{"ws":["miete.pdf (Page 2)"],"kb":[],"used":true,"searched":{"ws":["miete.pdf (Page 2)","strom.pdf (Page 1)"]},"evidence":[
            {"label":"miete.pdf (Page 2)","ui":"miete.pdf (Page 2)","file":"miete.pdf","page":2,"scope":"ws","document_id":1,"passages":["Geheimsatz aus dem Vertrag"]},
            {"label":"strom.pdf (Page 1)","ui":"strom.pdf (Page 1)","file":"strom.pdf","page":1,"scope":"ws","document_id":2,"passages":["Nicht benutzt"]}]}"""
        pc.tell("sources/" + java.net.URLEncoder.encode(saved, "UTF-8").replace("+", "%20"))
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Welche Frist?")
        until("answered") { vm.state.value.lines.lastOrNull()?.sources?.hasPassages == true }
        val sources = vm.state.value.lines.last().sources
        assertEquals(listOf("miete.pdf"), sources.used.map { it.name })
        assertEquals(listOf("Geheimsatz aus dem Vertrag"), sources.used.single().places.single().passages)
        // nothing of it is in the app's files: settings, cache or anything else
        until("idle") { !vm.state.value.busy && vm.state.value.answeringFor == null }
        val files = java.io.File(app.applicationInfo.dataDir).walk().filter { it.isFile }.toList()
        assertTrue("the app's files are looked at", files.any { it.name == "link.xml" })
        for (f in files) for (text in listOf("Geheimsatz", "Nicht benutzt")) assertFalse("${f.name}: $text", f.readBytes().toString(Charsets.UTF_8).contains(text))
        // another chat: gone from the memory too
        newChat(vm)
        assertTrue(vm.state.value.lines.isEmpty())
    }

    // ---- what the iPhone app said and this one did not (20 Dec 2026)

    @Test
    fun s55_thePhoneSaysWhenThePcHasReadTheDocument() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        vm.upload(vm.state.value.workspaces!!.first(), "brief.pdf", "abc".toRequestBody("application/pdf".toMediaType()))
        until("sent") { vm.state.value.info?.text == R.string.uploaded }
        assertFalse("the next one can go out meanwhile", vm.state.value.uploading)
        pc.tell("document/indexed")
        pass(3) // it asks every two seconds of the app's own time
        until("read") { vm.state.value.info?.text == R.string.upload_ready }
        assertNull(vm.state.value.notice)
    }

    @Test
    fun s56_aDocumentThePcCannotReadIsNotCalledRead() {
        val pc = pc()
        paired(pc)
        pc.tell("document/failed")
        val vm = startApp()
        home(vm)
        vm.upload(vm.state.value.workspaces!!.first(), "kaputt.pdf", "abc".toRequestBody("application/pdf".toMediaType()))
        until("sent") { vm.state.value.info?.text == R.string.uploaded }
        pass(3)
        until("said") { vm.state.value.notice?.text == R.string.upload_unreadable }
        assertNull(vm.state.value.info)
    }

    @Test
    fun s57_aFileOver100MbIsRefusedBeforeSending() {
        val pc = pc()
        paired(pc)
        val vm = startApp()
        home(vm)
        var done = 0
        val large = object : okhttp3.RequestBody() {
            override fun contentType() = "video/mp4".toMediaType()
            override fun contentLength() = 100L * 1024 * 1024 + 1
            override fun writeTo(sink: okio.BufferedSink) = error("nothing of it may be read")
        }
        vm.upload(vm.state.value.workspaces!!.first(), "gross.pdf", large) { done++ }
        until("refused") { vm.state.value.notice?.problem == Problem.TOO_LARGE && done == 1 }
        assertFalse(vm.state.value.uploading)
        assertNull(vm.state.value.info)
        assertEquals(0, pc.uploads.size)
    }

    @Test
    fun s58_stopIsNotedAtOnce() {
        val pc = pc()
        paired(pc)
        pc.tell("answer/300/20")
        val vm = startApp()
        home(vm)
        newChat(vm)
        vm.ask("Lang")
        until("streams") { vm.state.value.lines.lastOrNull()?.text?.contains("Wort2") == true }
        assertFalse(vm.state.value.stopping)
        vm.stop()
        assertTrue(vm.state.value.stopping)
        until("stopped") { vm.state.value.answeringFor == null }
        assertFalse(vm.state.value.stopping)
        // the next question of the same chat does not begin as "Stopping"
        vm.ask("Noch eine")
        assertFalse(vm.state.value.stopping)
        vm.stop()
        until("stopped too") { vm.state.value.answeringFor == null }
    }

    /** Line T, 26 Dec 2026: removed on one PC while the other is off; "no longer paired" was covered by the other's error */
    @Test
    fun s59_theNoticeThatThePhoneWasRemovedIsNotCoveredByTheNextPc() {
        val a = pc("PC-A")
        val b = pc("PC-B")
        paired(b, "PC-B")
        val link = paired(a)
        b.close()       // the other PC is off
        val vm = startApp()
        home(vm)
        a.tell("remove/${link.deviceId}")
        vm.refreshAll()
        until("the pairing with A is gone, B is in use") { vm.state.value.link?.pcName == "PC-B" }
        // B's own "cannot be reached" comes meanwhile
        repeat(100) { idle(); Thread.sleep(20) }
        assertFalse(LinkStore(app).all().any { it.pcName == "PC-A" })
        assertEquals("the user learns why", Problem.UNPAIRED, vm.state.value.notice?.problem)
        vm.refreshAll()
        repeat(50) { idle(); Thread.sleep(20) }
        assertEquals("a new try for B does not cover it either", Problem.UNPAIRED, vm.state.value.notice?.problem)
        // dismissed: B's own notice may show now
        vm.dismissNotice()
        vm.refreshAll()
        until("then B's own notice") { vm.state.value.notice?.problem.let { it != null && it != Problem.UNPAIRED } }
    }
}
