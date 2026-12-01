package com.starkllm.app.screens

import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotSelected
import androidx.compose.ui.test.assertIsSelected
import android.app.Application
import android.appwidget.AppWidgetManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.TextView
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onNodeWithText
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

/** Ten languages, the largest text, dark and light, sideways, sharing, the app ended and started, background, widgets */
class StatesTest : ScreenTest() {
    private val app get() = ApplicationProvider.getApplicationContext<Application>()
    private val languages = listOf("en", "de", "es", "fr", "it", "tr", "ar", "fa", "zh-rCN", "ja")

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
            R.string.calendar_auto, R.string.calendar_islamic, R.string.netlevel_home, R.string.netlevel_confidential, R.string.new_chat, R.string.queue_send_again, R.string.copy).map { activity.getString(it) }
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

    private fun withLevel(level: String?, role: String = "manage", actions: List<String> = listOf("backup-now", "go-offline")) =
        Demo.state(level = role).copy(screen = Screen.ThisPc, pc = com.starkllm.app.data.PcStatus(level = role, actions = if (role == "manage") actions else emptyList(), networkLevel = level))

    @Test fun t24_theLevels() = everywhere("levels", false) { a, vm -> ThisPcScreen(withLevel("home"), vm, a, openDrawer = {}) }
    @Test fun t25_theLevelsSideways() = everywhere("levels", true) { a, vm -> ThisPcScreen(withLevel("connected"), vm, a, openDrawer = {}) }

    @Test
    fun t26_theLevelInForceIsMarkedAndOnlyAStricterOneCanBeChosen() {
        fun check(level: String, role: String, choose: Set<String>) {
            show { a, vm -> ThisPcScreen(withLevel(level, role), vm, a, openDrawer = {}) }
            for (l in listOf("connected", "home", "confidential")) {
                val n = compose.onNodeWithTag("level-$l").performScrollTo()
                if (l == level) n.assertIsSelected() else n.assertIsNotSelected()
                if (l == level || l in choose) n.assertIsEnabled() else n.assertIsNotEnabled()
            }
            assertTrue("the old button is gone", nodesWithText(activity.getString(R.string.action_offline)).isEmpty())
            close()
        }
        check("connected", "manage", setOf("confidential"))
        check("home", "manage", setOf("confidential"))
        check("confidential", "manage", emptySet())
        for (role in listOf("ask", "work")) check("connected", role, emptySet())
    }

    @Test
    fun t27_anOlderPcKeepsItsButtonAndShowsNoLevel() {
        for (level in listOf(null, "cosmic")) {
            show { a, vm -> ThisPcScreen(withLevel(level), vm, a, openDrawer = {}) }
            compose.onNodeWithTag("levels").assertDoesNotExist()
            assertTrue(nodesWithText(activity.getString(R.string.action_offline)).isNotEmpty())
            close()
        }
    }

    @Test
    fun t28_confidentialAsksAndNeedsAScreenLock() {
        val lock = org.robolectric.shadow.api.Shadow.extract<org.robolectric.shadows.ShadowBiometricManager>(
            app.getSystemService(android.hardware.biometrics.BiometricManager::class.java))
        lock.setCanAuthenticate(false)
        show { a, vm -> ThisPcScreen(withLevel("connected").copy(queue = Demo.queue), vm, a, openDrawer = {}) }
        compose.onNodeWithTag("level-confidential").performScrollTo().performClick()
        compose.waitForIdle()
        // the phone of the test has no screen lock: nothing is asked, and it is said why
        assertTrue(nodesWithText(activity.getString(R.string.action_offline_confirm)).isEmpty())
        assertEquals(R.string.app_lock_unavailable, vm.state.value.info?.text)
        close()
        shadowOf(app.getSystemService(android.app.KeyguardManager::class.java)).setIsDeviceSecure(true)
        lock.setCanAuthenticate(true)
        show { a, vm -> ThisPcScreen(withLevel("connected").copy(queue = Demo.queue), vm, a, openDrawer = {}) }
        compose.onNodeWithTag("level-confidential").performScrollTo().performClick()
        compose.waitForIdle()
        assertTrue(nodesWithText(activity.getString(R.string.action_offline_confirm)).isNotEmpty())
        assertTrue("what waits is said", nodesWithText("${activity.getString(R.string.queue_title)}: 2").isNotEmpty())
        assertEquals("nothing happened yet", null, vm.state.value.actionRunning)
        screenshot("level-confirm")
    }

    @Test
    fun t29_aPcThatIsNotReachedShowsWhatWasKnownWithTheTime() {
        val at = System.currentTimeMillis()
        for ((l, digits) in listOf("de" to "0123456789", "fa" to (0x06F0..0x06F9).joinToString("") { it.toChar().toString() })) {
            val state = withLevel("home").copy(hello = null, knownLevel = com.starkllm.app.data.KnownLevel(com.starkllm.app.data.NetworkLevel.HOME, at))
            show(device = FLIP5.replaceFirst("de-", "$l-")) { a, vm -> ThisPcScreen(state, vm, a, openDrawer = {}) }
            val texts = nodesWithText(activity.getString(R.string.netlevel_home)).flatMap { it.config[androidx.compose.ui.semantics.SemanticsProperties.Text] }.map { it.text }
            assertTrue("$l $texts", texts.any { t -> t.count { it in digits } >= 3 })
            compose.onNodeWithTag("levels").assertDoesNotExist()
            screenshot("level-last-known-$l")
            close()
        }
        // not reached, and nothing known: nothing is claimed
        show { a, vm -> ThisPcScreen(withLevel(null).copy(hello = null), vm, a, openDrawer = {}) }
        assertTrue(listOf(R.string.netlevel_home, R.string.netlevel_confidential).all { nodesWithText(activity.getString(it)).isEmpty() })
    }

    @Test
    fun t30_homeSaysTheLevelOnlyWhenItIsNotConnected() {
        show { a, vm -> HomeScreen(withLevel("home").copy(screen = Screen.Home), vm, a, openDrawer = {}, focusAsk = 0) }
        assertTrue(nodesWithText("· ${activity.getString(R.string.netlevel_home)}").isNotEmpty())
        close()
        show { a, vm -> HomeScreen(withLevel("connected").copy(screen = Screen.Home), vm, a, openDrawer = {}, focusAsk = 0) }
        assertTrue(nodesWithText("· ${activity.getString(R.string.netlevel_connected)}").isEmpty())
    }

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
    private fun field() = compose.onAllNodes(hasSetTextAction()).fetchSemanticsNodes()
    private fun inField(text: String) = field().any { it.config[androidx.compose.ui.semantics.SemanticsProperties.EditableText].text.contains(text) }

    private fun model(a: MainActivity) = androidx.lifecycle.ViewModelProvider(a)[com.starkllm.app.AppViewModel::class.java]

    @Test
    fun t09_whatWasTypedOutlivesTheEndOfTheProcess() {
        paired()
        launch().use { s ->
            settle { field().isNotEmpty() }
            compose.onNode(hasSetTextAction()).performTextInput("Was ist offen?")
            s.recreate()
            settle { inField("Was ist offen?") }
        }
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
        launch(share(null, "Was steht hier? " + "x".repeat(30_000), "text/plain")).use {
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
            assertTrue("$l: $rows", rows.single().contains("Finanzamt · 12,00 EUR"))
        }
    }

    @Test
    fun t21_withTheLockOnTheWidgetNamesNobody() {
        AppPrefs(app).cachedDeadlines = listOf(Deadline("a", "2026-12-03", sender = "Finanzamt", amount = "12,00 EUR", state = "soon"))
        AppPrefs(app).appLock = true
        for (l in listOf("de", "ar", "fa")) assertTrue(widget(l, 1f).none { it.contains("Finanzamt") || it.contains("12,00") })
    }

    @Test
    fun t22_anEmptyWidgetSaysSo() = assertEquals(listOf("Keine offenen Fristen."), widget("de", 1f))
}
