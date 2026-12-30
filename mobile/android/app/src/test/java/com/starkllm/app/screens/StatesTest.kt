package com.starkllm.app.screens

import android.app.Application
import android.appwidget.AppWidgetManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.TextView
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import com.starkllm.app.AnswerService
import com.starkllm.app.MainActivity
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.Workspace
import com.starkllm.app.pc.FakeAndroidKeyStore
import com.starkllm.app.data.Link
import com.starkllm.app.data.LinkStore
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.DeadlinesScreen
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.SettingsScreen
import com.starkllm.app.ui.ThisPcScreen
import com.starkllm.app.ui.WorkspacesScreen
import com.starkllm.app.widget.DeadlinesWidget
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.robolectric.Robolectric
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf

/** Twelve languages, the largest text, dark and light, sideways, sharing, the app ended and started, background, widgets */
class StatesTest : ScreenTest() {
    private val app get() = ApplicationProvider.getApplicationContext<Application>()
    private val languages = listOf("en", "de", "es", "fr", "it", "tr", "ar", "fa", "zh", "ja", "pt", "ru", "hi", "in")

    @Before
    fun freshApp() {
        FakeAndroidKeyStore.install()
        // AndroidX keeps its factory for the whole process, with the application of the first test
        androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory::class.java.declaredFields
            .filter { java.lang.reflect.Modifier.isStatic(it.modifiers) && it.type == androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory::class.java }
            .forEach { it.isAccessible = true; it.set(null, null) }
    }

    private fun device(language: String, sideways: Boolean = false) =
        if (sideways) "$language-w829dp-h339dp-land-510dpi" else "$language-w288dp-h704dp-port-600dpi"

    /** one line by design, with "…" */
    private val ownLimit = setOf("Demo-PC", "Briefe", "192.168.0.10")

    private fun check(name: String, problems: MutableList<String>) {
        runCatching { assertEveryTapTargetIsLabelled() }.onFailure { problems += "$name: ${it.message}" }
        // buttons and headings must be whole; long letters' texts end with "…" by design
        val texts = listOf(R.string.mark_done, R.string.add_to_calendar, R.string.home_photo, R.string.nav_deadlines, R.string.recent_documents,
            R.string.action_backup, R.string.action_offline, R.string.unpair, R.string.add_pc, R.string.app_lock, R.string.reminders,
            R.string.calendar_auto, R.string.calendar_islamic, R.string.new_chat, R.string.queue_send_again, R.string.copy).map { activity.getString(it) }
        cutTexts().filter { c -> texts.any { c.endsWith(": $it") } }.forEach { problems += "$name cut: $it" }
    }

    private fun everywhere(name: String, sideways: Boolean, content: @androidx.compose.runtime.Composable (com.starkllm.app.ScreensTestActivity, com.starkllm.app.AppViewModel) -> Unit) {
        val problems = mutableListOf<String>()
        for (language in languages) for (theme in listOf("dark", "light")) {
            runCatching { show(device = device(language, sideways), fontScale = LARGEST_TEXT, theme = theme) { a, vm -> content(a, vm) } }
                .onFailure { problems += "$name $language $theme crashed: $it" }
                .onSuccess { check("$name $language $theme", problems); if (theme == "light" && language in setOf("fa", "de", "tr")) screenshot("state-$name-$language${if (sideways) "-land" else ""}") }
            close()
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }

    @Test fun t01_home() = everywhere("home", false) { a, vm -> HomeScreen(Demo.state(queue = Demo.queue), vm, a, openDrawer = {}, focusAsk = 0) }
    @Test fun t02_homeSideways() = everywhere("home", true) { a, vm -> HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }
    @Test fun t03_chat() = everywhere("chat", false) { a, vm -> ChatScreen(Demo.state().copy(screen = Demo.chat, lines = Demo.chatLines), vm, Demo.chat, a) }
    @Test fun t04_chatSideways() = everywhere("chat", true) { a, vm -> ChatScreen(Demo.state().copy(screen = Demo.chat, lines = Demo.chatLines), vm, Demo.chat, a) }
    @Test fun t05_deadlines() = everywhere("deadlines", false) { _, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
    @Test fun t06_thisPc() = everywhere("pc", false) { a, vm -> ThisPcScreen(Demo.state(level = "manage").copy(screen = Screen.ThisPc), vm, a, openDrawer = {}) }
    @Test fun t07_settings() = everywhere("settings", false) { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {}) }
    @Test fun t08_workspaces() = everywhere("workspaces", false) { _, vm -> WorkspacesScreen(Demo.state().copy(screen = Screen.Workspaces), vm, openDrawer = {}) }
    @Test fun t09_documents() = everywhere("documents", false) { _, vm -> com.starkllm.app.ui.DocumentsScreen(Demo.state().copy(screen = Screen.Documents), vm, openDrawer = {}) }
    @Test fun t10_privacy() = everywhere("privacy", false) { a, vm -> com.starkllm.app.ui.PrivacyScreen(Demo.state(level = "manage").copy(screen = Screen.Privacy), vm, a, openDrawer = {}) }

    // ---- the app as a whole

    private fun paired() = LinkStore(app).save(Link("Demo-PC", listOf("127.0.0.1"), 9, "f".repeat(43), "d", "t"))

    private fun launch(intent: Intent = Intent(app, MainActivity::class.java)) = ActivityScenario.launch<MainActivity>(intent.setClass(app, MainActivity::class.java))

    /** the first frames, and what the app reads on its start */
    private fun settle(what: () -> Boolean) {
        val end = System.currentTimeMillis() + 5_000
        while (System.currentTimeMillis() < end) {
            shadowOf(android.os.Looper.getMainLooper()).idle()
            compose.waitForIdle()
            if (what()) return
            Thread.sleep(20)
        }
        throw AssertionError("not on the screen; texts: " + compose.onAllNodes(androidx.compose.ui.test.SemanticsMatcher("any") { true }, useUnmergedTree = true)
            .fetchSemanticsNodes().flatMap { it.config.getOrElseNullable(androidx.compose.ui.semantics.SemanticsProperties.Text) { null }.orEmpty() })
    }
    private fun seen(text: String) = settle { nodesWithText(text).isNotEmpty() }
    /** the question field (the drawer's search field is there too, closed) */
    private fun question() = hasSetTextAction() and !androidx.compose.ui.test.hasText(app.getString(R.string.search_chats))
    private fun field() = compose.onAllNodes(question()).fetchSemanticsNodes()
    private fun inField(text: String) = field().any { it.config[androidx.compose.ui.semantics.SemanticsProperties.EditableText].text.contains(text) }

    private fun model(a: MainActivity) = androidx.lifecycle.ViewModelProvider(a)[com.starkllm.app.AppViewModel::class.java]

    /** the PC of these tests is not there: its workspaces as if it had sent them */
    private fun withWorkspaces(s: ActivityScenario<MainActivity>, list: List<Workspace> = listOf(Workspace(1, "Briefe"))) = s.onActivity { a ->
        val field = com.starkllm.app.AppViewModel::class.java.getDeclaredField("_state").apply { isAccessible = true }
        @Suppress("UNCHECKED_CAST")
        (field.get(model(a)) as kotlinx.coroutines.flow.MutableStateFlow<com.starkllm.app.UiState>).let { f -> f.value = f.value.copy(workspaces = list) }
    }

    @Test
    fun t09_whatWasTypedOutlivesTheEndOfTheProcess() {
        paired()
        launch().use { s ->
            // Today has no field (chat page F): a new chat
            withWorkspaces(s)
            s.onActivity { a -> model(a).startNewChat() }
            settle { field().isNotEmpty() }
            compose.onNode(question()).performTextInput("Was ist offen?")
            s.recreate()
            settle { inField("Was ist offen?") }
        }
    }

    // ---- tablet test, 22 Dec 2026

    /**
     * Android ended the app in the background (a new activity and a new model from the saved state): the new chat is
     * open again with what was typed. The app came back on Today and the question was gone.
     */
    @Test
    fun t09b_whatWasTypedIsBackAfterAndroidEndedTheApp() {
        paired()
        val kept = Bundle()
        val first = Robolectric.buildActivity(MainActivity::class.java).setup()
        model(first.get()).let { vm ->
            val field = com.starkllm.app.AppViewModel::class.java.getDeclaredField("_state").apply { isAccessible = true }
            @Suppress("UNCHECKED_CAST")
            (field.get(vm) as kotlinx.coroutines.flow.MutableStateFlow<com.starkllm.app.UiState>).let { f -> f.value = f.value.copy(workspaces = listOf(Workspace(1, "Briefe"))) }
            vm.startNewChat()
        }
        settle { field().isNotEmpty() }
        compose.onNode(question()).performTextInput("Was ist offen?")
        compose.waitForIdle()
        first.pause().stop().saveInstanceState(kept).destroy()
        val second = Robolectric.buildActivity(MainActivity::class.java).setup(kept)
        try {
            assertTrue("the chat is open again: ${model(second.get()).state.value.screen}", model(second.get()).state.value.screen is Screen.Chat)
            settle { inField("Was ist offen?") }
        } finally {
            second.pause().stop().destroy()
        }
    }

    @Test
    fun t09c_theOpenScreenIsTakenOnceAndOnlyForThePcInUse() {
        paired()
        val link = LinkStore(app).current()!!
        val chat = Screen.Chat(Workspace(1, "Briefe"), null, "", Screen.Home, nonce = 5, kept = listOf("a"))
        val saved = com.starkllm.app.ScreenRestore.save(chat, link.id)
        val vm = com.starkllm.app.AppViewModel(app)
        vm.restoreScreen(saved)
        assertEquals(chat, vm.state.value.screen)
        // the activity only turned: the model is there already and keeps its screen
        vm.go(Screen.Settings)
        vm.restoreScreen(saved)
        assertEquals(Screen.Settings, vm.state.value.screen)
        for (screen in listOf(Screen.Deadlines, Screen.Documents, Screen.Chats(Workspace(2, "Buch")), chat.copy(chatId = 7, title = "Miete", from = Screen.Chats(Workspace(1, "Briefe"))))) {
            assertEquals(screen, com.starkllm.app.ScreenRestore().take(com.starkllm.app.ScreenRestore.save(screen, link.id), link.id))
        }
        // nothing kept, not readable, another PC, not paired
        assertNull(com.starkllm.app.ScreenRestore().take(null, link.id))
        assertNull(com.starkllm.app.ScreenRestore().take("{", link.id))
        assertNull(com.starkllm.app.ScreenRestore().take(com.starkllm.app.ScreenRestore.save(chat, "another"), link.id))
        assertNull(com.starkllm.app.ScreenRestore().take(saved, null))
    }

    /** Text shared while a new chat was open was lost, and what was typed there too */
    @Test
    fun t10c_sharedTextComesIntoTheNewChatThatIsOpenBelowWhatIsTyped() {
        paired()
        launch().use { s ->
            withWorkspaces(s)
            s.onActivity { a -> model(a).startNewChat() }
            settle { field().isNotEmpty() }
            compose.onNode(question()).performTextInput("Was heisst das?")
            s.onActivity { a -> model(a).sharedText("Die Miete steigt im Januar.") }
            settle { inField("Die Miete steigt im Januar.") }
            assertTrue("what was typed is still there", inField("Was heisst das?"))
            // the cursor is at the end of what came in, not before it
            val node = field().single { it.config[androidx.compose.ui.semantics.SemanticsProperties.EditableText].text.contains("Die Miete") }
            val length = node.config[androidx.compose.ui.semantics.SemanticsProperties.EditableText].text.length
            assertEquals(androidx.compose.ui.text.TextRange(length), node.config[androidx.compose.ui.semantics.SemanticsProperties.TextSelectionRange])
            s.onActivity { a -> assertNull(model(a).state.value.draft) }
        }
    }

    // ---- tablet retest, 22 Dec 2026: the PC out of reach the whole time, its workspaces never kept on the tablet

    /** The PC in use chosen again in the list: the chosen workspace and the kept deadlines were forgotten, so no chat could be opened */
    @Test
    fun t10j_choosingThePcInUseAgainForgetsNothing() {
        paired()
        val prefs = AppPrefs(app)
        prefs.workspaceId = 3
        prefs.cachedDeadlines = emptyList()
        val vm = com.starkllm.app.AppViewModel(app)
        vm.go(Screen.Settings)
        vm.switchPc(LinkStore(app).current()!!.id)
        assertEquals(Screen.Home, vm.state.value.screen)
        assertEquals(3, vm.state.value.workspaceId)
        assertEquals(3, AppPrefs(app).workspaceId)
        assertTrue("the kept deadlines are still there", AppPrefs(app).deadlinesKept)
        assertNotNull("New chat has its place", vm.state.value.let { s -> s.workspace ?: Workspace(s.workspaceId).takeIf { s.workspaceId > 0 } })
    }

    /** Offline, the workspace known by its number only: shared text opens a new chat, the cursor is at its end, and it outlives the end of the process */
    @Test
    fun t10k_offlineSharedTextOpensANewChatAndOutlivesTheEndOfTheProcess() {
        paired()
        AppPrefs(app).workspaceId = 1
        val kept = Bundle()
        val first = Robolectric.buildActivity(MainActivity::class.java).setup()
        model(first.get()).sharedText("Die Miete steigt im Januar.")
        settle { inField("Die Miete steigt im Januar.") }
        val node = field().single { it.config[androidx.compose.ui.semantics.SemanticsProperties.EditableText].text.contains("Die Miete") }
        assertEquals(androidx.compose.ui.text.TextRange("Die Miete steigt im Januar.".length), node.config[androidx.compose.ui.semantics.SemanticsProperties.TextSelectionRange])
        compose.onNode(question()).performTextInput(" Stimmt das?")
        compose.waitForIdle()
        first.pause().stop().saveInstanceState(kept).destroy()
        val second = Robolectric.buildActivity(MainActivity::class.java).setup(kept)
        try {
            settle { inField("Die Miete steigt im Januar. Stimmt das?") }
        } finally {
            second.pause().stop().destroy()
        }
    }

    /** No workspace is known at all (never read, none chosen): the text is kept, the app says so, and the chat opens when the PC answers */
    @Test
    fun t10l_sharedTextWithoutAnyWorkspaceWaitsAndSaysSo() {
        paired()
        launch().use { s ->
            s.onActivity { a -> model(a).sharedText("Die Miete steigt im Januar.") }
            seen(app.getString(R.string.share_waits))
            s.onActivity { a -> assertEquals("Die Miete steigt im Januar.", model(a).state.value.draft) }
            withWorkspaces(s)
            settle { inField("Die Miete steigt im Januar.") }
        }
    }

    @Test
    fun t10d_aChatThatIsNotOpenLeavesTheSharedTextAlone() {
        val new = Demo.chat.copy(chatId = null, nonce = 3)
        assertTrue(com.starkllm.app.ui.takesDraft(new, open = true, draftFor = null))
        assertFalse("fading out", com.starkllm.app.ui.takesDraft(new, open = false, draftFor = null))
        assertFalse("a chat with answers", com.starkllm.app.ui.takesDraft(Demo.chat, open = true, draftFor = null))
        // a question that could not be kept goes back to its own chat
        assertTrue(com.starkllm.app.ui.takesDraft(Demo.chat, open = true, draftFor = Demo.chat.nonce))
        assertFalse(com.starkllm.app.ui.takesDraft(new, open = true, draftFor = Demo.chat.nonce))
    }

    /** "Not a pairing code" was still on Today after the pairing page was left */
    @Test
    fun t10e_theNoticeOfThePairingPageStaysThere() {
        paired()
        val vm = com.starkllm.app.AppViewModel(app)
        vm.addPc()
        vm.scanned("hello")
        assertNotNull(vm.state.value.notice)
        assertTrue(vm.back())
        assertEquals(Screen.Home, vm.state.value.screen)
        assertNull(vm.state.value.notice)
    }

    /** Not paired yet: the settings (the language above all) can be opened from the pairing page, Back returns to it */
    @Test
    fun t10f_theSettingsOpenBeforePairing() {
        launch().use { s ->
            s.onActivity { a -> model(a).introDone() }
            settle { compose.onAllNodes(androidx.compose.ui.test.hasTestTag("pair-settings")).fetchSemanticsNodes().isNotEmpty() }
            compose.onNode(androidx.compose.ui.test.hasTestTag("pair-settings")).performClick()
            settle { compose.onAllNodes(androidx.compose.ui.test.hasTestTag("language-picker")).fetchSemanticsNodes().isNotEmpty() }
            assertTrue("no menu without a PC", compose.onAllNodes(androidx.compose.ui.test.hasContentDescription(app.getString(R.string.menu))).fetchSemanticsNodes().isEmpty())
            s.onActivity { a ->
                assertTrue(model(a).back())
                assertEquals(Screen.Pair, model(a).state.value.screen)
            }
        }
    }

    @Test
    fun t10h_theCursorIsAtTheEndOfTextFromOutsideAndStaysWhereTheUserTypes() {
        val typing = androidx.compose.ui.text.input.TextFieldValue("Was ist offen?", androidx.compose.ui.text.TextRange(3))
        assertTrue(com.starkllm.app.ui.fieldFor("Was ist offen?", typing) === typing)
        val shared = com.starkllm.app.ui.fieldFor("Die Miete steigt.\nWas ist offen?", typing)
        assertEquals(androidx.compose.ui.text.TextRange(shared.text.length), shared.selection)
        assertEquals(androidx.compose.ui.text.TextRange(0), com.starkllm.app.ui.fieldFor("", typing).selection)
    }

    /** The rows of the languages were 36 dp high: every choice in the settings is at least 48 dp, a finger's height */
    @Test
    fun t10i_theLanguagesAndCalendarsAreHighEnoughForAFinger() {
        var density = 1f
        show(fontScale = 1.0f) { a, vm ->
            val d = androidx.compose.ui.platform.LocalDensity.current
            androidx.compose.runtime.SideEffect { density = d.density }
            SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {})
        }
        val rows = compose.onAllNodes(androidx.compose.ui.test.SemanticsMatcher("a language or a calendar") { n ->
            n.config.getOrElseNullable(androidx.compose.ui.semantics.SemanticsProperties.TestTag) { null }.orEmpty().let { it.startsWith("language-") && it != "language-picker" || it.startsWith("calendar-") }
        }).fetchSemanticsNodes()
        assertTrue("rows: ${rows.size}", rows.size >= 13)
        for (row in rows) assertTrue("${row.config[androidx.compose.ui.semantics.SemanticsProperties.TestTag]}: ${row.size.height / density} dp", row.size.height >= 48 * density - 1)
    }

    /** The drawer's search was still filled in when the drawer was opened the next time */
    @Test
    fun t10g_theDrawersSearchIsEmptyAgainAfterClosing() {
        val open = androidx.compose.runtime.mutableStateOf(true)
        show(fontScale = 1.0f) { _, vm -> com.starkllm.app.ui.Drawer(Demo.state(), vm, open = open.value) {} }
        fun typed() = compose.onNode(hasSetTextAction()).fetchSemanticsNode().config[androidx.compose.ui.semantics.SemanticsProperties.EditableText].text
        compose.onNode(hasSetTextAction()).performTextInput("Steuer")
        compose.waitForIdle()
        assertEquals("Steuer", typed())
        open.value = false
        compose.waitForIdle()
        assertEquals("", typed())
    }

    private fun share(uri: Uri?, text: String? = null, type: String = "application/pdf") = Intent(Intent.ACTION_SEND).apply {
        this.type = type
        if (uri != null) putExtra(Intent.EXTRA_STREAM, uri)
        if (text != null) putExtra(Intent.EXTRA_TEXT, text)
    }

    @Test
    fun t10_aSharedFileWithoutAPairingSaysSo() {
        AppPrefs(app).introSeen = true
        launch(share(Uri.parse("content://com.example.files/a.pdf"))).use {
            seen(app.getString(R.string.share_not_paired))
        }
    }

    @Test
    fun t10b_sharedTextIsAskedAboutOrSentAsADocument() {
        paired()
        launch(share(null, "Die Miete steigt im Januar.", "text/plain")).use { s ->
            withWorkspaces(s)
            seen(app.getString(R.string.share_as_document))
            screenshotOfWindow("t-shared-text", 1)
            compose.onNodeWithText(app.getString(R.string.share_as_document)).performClick()
            settle { nodesWithText("Briefe").isNotEmpty() }
            assertTrue("now the workspace", nodesWithText(app.getString(R.string.share_ask)).isEmpty())
        }
        launch(share(null, "Die Miete steigt im Januar.", "text/plain")).use { s ->
            withWorkspaces(s)
            seen(app.getString(R.string.share_ask))
            compose.onNodeWithText(app.getString(R.string.share_ask)).performClick()
            settle { inField("Die Miete steigt im Januar.") }
            assertTrue(nodesWithText(app.getString(R.string.share_title)).isEmpty())
        }
    }

    @Test
    fun t11_aSharedFileOfTheAppItselfOrAPathIsRefused() {
        paired()
        for (uri in listOf("file:///data/data/${app.packageName}/shared_prefs/link.xml", "content://${app.packageName}.files/photos/a.jpg")) {
            launch(share(Uri.parse(uri))).use { s ->
                s.onActivity { assertTrue(uri, nodesWithText(app.getString(R.string.share_title)).isEmpty()) }
            }
        }
    }

    @Test
    fun t12_sharingWithAPcThatIsNotThereDoesNotSayThatItHasNoWorkspaces() {
        paired()
        launch(share(Uri.parse("content://com.example.files/a.pdf"))).use {
            seen(app.getString(R.string.share_title))
            assertTrue("it is not known yet whether there are workspaces", nodesWithText(app.getString(R.string.no_workspaces)).isEmpty())
        }
    }

    @Test
    fun t13_sharingWithManyWorkspacesReachesTheLast() {
        paired()
        launch(share(Uri.parse("content://com.example.files/a.pdf"))).use { s ->
            s.onActivity { a ->
                val vm = model(a)
                val field = com.starkllm.app.AppViewModel::class.java.getDeclaredField("_state").apply { isAccessible = true }
                @Suppress("UNCHECKED_CAST")
                (field.get(vm) as kotlinx.coroutines.flow.MutableStateFlow<com.starkllm.app.UiState>).let { f ->
                    f.value = f.value.copy(workspaces = (1..30).map { Workspace(it, "Bereich $it") })
                }
            }
            compose.waitForIdle()
            compose.onNodeWithText("Bereich 30").performScrollTo()
        }
    }

    @Test
    fun t14_aSharedTextIsInTheFieldAndCutToItsLimit() {
        paired()
        launch(share(null, "Was steht hier? " + "x".repeat(30_000), "text/plain")).use { s ->
            // a new chat takes the text once the workspaces are known (Today has no field since chat page F)
            withWorkspaces(s)
            seen(app.getString(R.string.share_ask))
            compose.onNodeWithText(app.getString(R.string.share_ask)).performClick()
            settle { inField("Was steht hier?") }
            assertTrue(field().first().config[androidx.compose.ui.semantics.SemanticsProperties.EditableText].length <= 20_000)
        }
    }

    @Test
    fun t15_aLockedAppShowsNothingOfASharedFile() {
        paired()
        AppPrefs(app).appLock = true
        launch(share(Uri.parse("content://com.example.files/geheim.pdf"))).use { s ->
            s.onActivity { a -> assertTrue(a.window.attributes.flags and android.view.WindowManager.LayoutParams.FLAG_SECURE != 0) }
            seen(app.getString(R.string.lock_title))
            assertTrue(nodesWithText(app.getString(R.string.share_title)).isEmpty())
        }
    }

    @Test
    fun t16_aTileOrWidgetTapInAnUnpairedAppLeadsToPairing() {
        AppPrefs(app).introSeen = true
        for (open in listOf(MainActivity.OPEN_ASK, MainActivity.OPEN_DEADLINES)) {
            launch(Intent().putExtra(MainActivity.EXTRA_OPEN, open)).use { s -> s.onActivity { assertEquals(Screen.Pair, model(it).state.value.screen) } }
        }
    }

    // ---- background

    @Test
    fun t17_theAnswerServiceEndsItselfWhenTheAnswerEndedBeforeItStarted() {
        AnswerService.start(app)
        AnswerService.stop(app)
        // Android ends the app when a service that was started for the foreground is stopped before it got there
        assertNull("not stopped from outside before it is in the foreground", shadowOf(app).nextStoppedService)
        val intent = shadowOf(app).nextStartedService
        assertNotNull(intent)
        val c = Robolectric.buildService(AnswerService::class.java, intent).create().startCommand(0, 1)
        assertNotNull("it was in the foreground", shadowOf(c.get()).lastForegroundNotification)
        assertTrue("and ended itself", shadowOf(c.get()).isStoppedBySelf)
    }

    @Test
    fun t18_theAnswerServiceIsStoppedWhenTheAnswerEnds() {
        AnswerService.start(app)
        val c = Robolectric.buildService(AnswerService::class.java, shadowOf(app).nextStartedService).create().startCommand(0, 1)
        assertFalse(shadowOf(c.get()).isStoppedBySelf)
        AnswerService.stop(app)
        assertNotNull(shadowOf(app).nextStoppedService)
        c.destroy()
    }

    @Test
    fun t19_afterThreeMinutesTheServiceEndsItself() {
        AnswerService.start(app)
        val c = Robolectric.buildService(AnswerService::class.java, shadowOf(app).nextStartedService).create().startCommand(0, 1)
        c.get().onTimeout(1)
        assertTrue(shadowOf(c.get()).isStoppedBySelf)
        AnswerService.stop(app)
        c.destroy()
    }

    // ---- widgets

    private fun widget(locale: String, scale: Float): List<String> {
        RuntimeEnvironment.setQualifiers("$locale-w411dp-h891dp-port-420dpi")
        RuntimeEnvironment.setFontScale(scale)
        val manager = AppWidgetManager.getInstance(app)
        val id = shadowOf(manager).createWidget(DeadlinesWidget::class.java, R.layout.widget_deadlines)
        manager.updateAppWidgetOptions(id, Bundle().apply {
            putInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 250); putInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 180)
        })
        DeadlinesWidget.update(app)
        val v = shadowOf(manager).getViewFor(id)
        return listOf(R.id.widget_row1, R.id.widget_row2, R.id.widget_row3, R.id.widget_empty).map { v.findViewById<TextView>(it) }
            .filter { it.visibility == View.VISIBLE }.map { it.text.toString() }
    }

    @Test
    fun t20_theWidgetInTenLanguagesAtTheLargestText() {
        AppPrefs(app).cachedDeadlines = listOf(Deadline("a", "2026-12-03", sender = "Finanzamt", amount = "12,00 EUR", state = "soon"))
        for (l in languages) for (scale in listOf(1f, 2f)) {
            val rows = widget(l, scale)
            assertEquals("$l $scale $rows", 1, rows.size)
            // in Arabic and Persian the sender and the amount are isolates (U+2068 .. U+2069), so their order stays
            assertTrue("$l: $rows", rows.single().replace("\u2068", "").replace("\u2069", "").contains("Finanzamt" + com.starkllm.app.ui.Words.separator(java.util.Locale.forLanguageTag(l)) + com.starkllm.app.ui.Words.amount("12,00 EUR", java.util.Locale.forLanguageTag(l))))
        }
    }

    @Test
    fun t21_withTheLockOnTheWidgetNamesNobody() {
        AppPrefs(app).cachedDeadlines = listOf(Deadline("a", "2026-12-03", sender = "Finanzamt", amount = "12,00 EUR", state = "soon"))
        AppPrefs(app).appLock = true
        for (l in listOf("de", "ar", "fa")) assertTrue(widget(l, 1f).none { it.contains("Finanzamt") || it.contains("12,00") })
    }

    @Test
    fun t22_anEmptyWidgetSaysSo() {
        assertEquals("never read", listOf("Öffnen Sie StarkLLM, um Ihre Fristen zu sehen."), widget("de", 1f))
        AppPrefs(app).cachedDeadlines = emptyList()
        assertEquals(listOf("Keine offenen Fristen."), widget("de", 1f))
    }

    @Test
    fun t23_aWidgetThatCannotReadTheDeadlinesNeverSaysThereAreNone() {
        AppPrefs(app).cachedDeadlines = listOf(Deadline("a", "2026-12-03", sender = "Finanzamt", amount = "12,00 EUR", state = "soon"))
        FakeAndroidKeyStore.KEYS.clear()
        for (lock in listOf(false, true)) {
            AppPrefs(app).appLock = lock
            for (l in languages) for (scale in listOf(1f, 2f)) {
                val rows = widget(l, scale)
                assertEquals("$l $scale $rows", 1, rows.size)
                assertTrue("$l: $rows", "StarkLLM" in rows.single())
            }
        }
    }
}
