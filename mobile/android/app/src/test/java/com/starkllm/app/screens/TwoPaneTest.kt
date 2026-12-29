package com.starkllm.app.screens

import android.app.Application
import androidx.compose.material3.Text
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.onRoot
import androidx.test.core.app.ApplicationProvider
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.data.Link
import com.starkllm.app.data.LinkStore
import com.starkllm.app.pc.FakeAndroidKeyStore
import com.starkllm.app.ui.ListPaneWidth
import com.starkllm.app.ui.StarkApp
import com.starkllm.app.ui.TwoPane
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * A wide window (the tablet held sideways, 1244 x 818 dp): the list and the page side by side, mirrored in Persian. A
 * phone and the tablet held upright keep the one page with the drawer.
 */
class TwoPaneTest : ScreenTest() {
    private val app get() = ApplicationProvider.getApplicationContext<Application>()

    @Before
    fun paired() {
        FakeAndroidKeyStore.install()
    }

    private fun start(device: String, then: (com.starkllm.app.AppViewModel) -> Unit = {}) {
        LinkStore(app).save(Link("Demo-PC", listOf("127.0.0.1"), 9, "f".repeat(43), "d", "t"))
        show(device = device, fontScale = 1f) { a, vm ->
            val d = androidx.compose.ui.platform.LocalDensity.current
            androidx.compose.runtime.SideEffect { density = d.density }
            StarkApp(vm, a, shared = null, onSharedDone = {}, focusAsk = 0, onExit = {})
        }
        then(vm)
        compose.waitForIdle()
    }

    private var density = 1f
    /** the width of what is drawn, in px */
    private fun window() = compose.onRoot().fetchSemanticsNode().boundsInRoot.width
    private fun bounds(tag: String) = compose.onAllNodes(hasTestTag(tag)).fetchSemanticsNodes().map { it.boundsInRoot }
    private fun menuButtons() = compose.onAllNodes(hasContentDescription(activity.getString(R.string.menu))).fetchSemanticsNodes()

    @Test
    fun sidewaysTheListIsBesideThePage() {
        start(SIDEWAYS)
        val list = bounds("list-pane").single()
        val page = bounds("page-pane").single()
        assertEquals("the list is at the left edge", 0f, list.left, 1f)
        assertEquals("the list is ${ListPaneWidth.value} dp wide at $density px per dp", ListPaneWidth.value * density, list.width, 3f)
        assertTrue("the page is right of the list: $list $page", page.left >= list.right)
        assertEquals("the page ends at the window's edge", window(), page.right, 2f)
        assertEquals("one list, always there", 1, bounds("drawer-new-chat").size)
        assertTrue("no menu button beside the list", menuButtons().isEmpty())
        screenshot("two-pane-home")
    }

    @Test
    fun inPersianTheListIsOnTheRight() {
        start(SIDEWAYS.replaceFirst("de-", "fa-ldrtl-"))
        val list = bounds("list-pane").single()
        val page = bounds("page-pane").single()
        assertEquals("the list ends at the right edge", window(), list.right, 2f)
        assertTrue("the page is left of the list: $list $page", page.right <= list.left)
        assertEquals(0f, page.left, 1f)
        screenshot("two-pane-home-fa")
    }

    /**
     * Tablet check of 2.9.0 (25 Dec 2026): TalkBack did not see the list; its items were 2 px wide in the accessibility
     * tree, because the page's closed drawer lay over the list. Each item is now there at its full width.
     */
    @Test
    fun talkBackSeesTheListBesideThePage() {
        // as with TalkBack on: Compose builds its accessibility tree only while a screen reader is running
        val manager = screenReaderOn(ApplicationProvider.getApplicationContext<Application>())
        start(SIDEWAYS)
        val views = generateSequence(listOf(activity.window.decorView)) { level ->
            level.flatMap { v -> if (v is android.view.ViewGroup) (0 until v.childCount).map(v::getChildAt) else emptyList() }.ifEmpty { null }
        }.flatten().filter { it.javaClass.simpleName == "AndroidComposeView" }.toList()
        // the window asks its own context, which may hold another manager than the app's: that one is switched on too
        val own = screenReaderOn(views.first().context)
        views.forEach(::rebuildTree)
        compose.waitForIdle()
        // the window that holds the list: its tree has a root
        val view = views.firstOrNull { androidx.core.view.ViewCompat.getAccessibilityNodeProvider(it)?.createAccessibilityNodeInfo(-1) != null }
            ?: views.first()
        val where = "${views.size} Compose windows, ${view.width}x${view.height}, attached ${view.isAttachedToWindow}"
        val provider = androidx.core.view.ViewCompat.getAccessibilityNodeProvider(view)
        assertTrue("the window has an accessibility tree", provider != null)
        val item = compose.onAllNodes(hasTestTag("drawer-new-chat")).fetchSemanticsNodes().single()
        val info = provider!!.createAccessibilityNodeInfo(item.id)
        assertTrue("New chat in the list is in the accessibility tree; same manager ${own === manager}; $where; ${treeReport(provider, own, item)}", info != null)
        val shown = android.graphics.Rect().also { info!!.getBoundsInScreen(it) }
        assertTrue("New chat in the list is ${shown.width()} px wide for TalkBack, not cut by the page: $shown", shown.width() > item.boundsInRoot.width * 0.9f)
    }

    /** a screen reader as TalkBack: on, touch exploration on, one service; off and on again, so that listeners hear it */
    private fun screenReaderOn(context: android.content.Context): android.view.accessibility.AccessibilityManager {
        val manager = context.getSystemService(android.content.Context.ACCESSIBILITY_SERVICE) as android.view.accessibility.AccessibilityManager
        org.robolectric.Shadows.shadowOf(manager).apply {
            setEnabledAccessibilityServiceList(listOf(android.accessibilityservice.AccessibilityServiceInfo()))
            setTouchExplorationEnabled(true)
            setEnabled(false)
            setEnabled(true)
        }
        return manager
    }

    /**
     * Compose keeps the nodes TalkBack may see (the uncovered ones) in a list it builds once and rebuilds after changes;
     * under Robolectric it can stay the empty first list. Its own test switch marks the list as old, so it is built anew
     * from the window as drawn.
     */
    private fun rebuildTree(view: android.view.View) {
        val delegate = generateSequence<Class<*>>(view.javaClass) { it.superclass }.flatMap { it.declaredFields.asSequence() }
            .map { f -> f.isAccessible = true; f.get(view) }
            .firstOrNull { it?.javaClass?.simpleName == "AndroidComposeViewAccessibilityDelegateCompat" }
            ?: error("no accessibility delegate in ${view.javaClass.name}")
        val switch = delegate.javaClass.methods.firstOrNull { it.name.startsWith("setAccessibilityForceEnabledForTesting") }
            ?: error("no test switch in ${delegate.javaClass.name}")
        switch.invoke(delegate, true)
    }

    /** what TalkBack would get: how many nodes are in the tree, and every node at the item's place (in drawing order) */
    private fun treeReport(
        provider: androidx.core.view.accessibility.AccessibilityNodeProviderCompat,
        manager: android.view.accessibility.AccessibilityManager,
        item: androidx.compose.ui.semantics.SemanticsNode,
    ): String {
        val all = compose.onAllNodes(androidx.compose.ui.test.SemanticsMatcher("any") { true }, useUnmergedTree = true).fetchSemanticsNodes()
        val inTree = all.filter { provider.createAccessibilityNodeInfo(it.id) != null }
        val center = item.boundsInRoot.center
        val over = all.filter { it.boundsInRoot.contains(center) }.joinToString(" | ") { n ->
            val tag = n.config.getOrNull(androidx.compose.ui.semantics.SemanticsProperties.TestTag)
            "${n.id}${tag?.let { " $it" } ?: ""} ${n.boundsInRoot} tree=${n in inTree}"
        }
        return "screen reader on: ${manager.isEnabled}/${manager.isTouchExplorationEnabled}, root in tree: " +
            "${provider.createAccessibilityNodeInfo(-1) != null}, nodes in tree ${inTree.size} of ${all.size}, " +
            "item ${item.id} ${item.boundsInRoot}, nodes at its centre: $over"
    }

    @Test
    fun aPlaceOpensBesideTheList() {
        start(SIDEWAYS) { it.go(Screen.Settings) }
        assertEquals(1, bounds("list-pane").size)
        val picker = bounds("language-picker").single()
        assertTrue("the settings are in the page: $picker", picker.left >= bounds("list-pane").single().right)
        assertTrue(menuButtons().isEmpty())
    }

    /** is the drawer lying over the page? (closed, it is beside the window) */
    private fun drawerOpen(): Boolean {
        compose.mainClock.advanceTimeBy(1_000)
        compose.waitForIdle()
        return compose.onAllNodes(hasTestTag("drawer-new-chat")).fetchSemanticsNodes().any { it.boundsInRoot.width > 1f && it.boundsInRoot.right > 1f }
    }

    /** Tablet retest, 22 Dec 2026: the pairing page opened with the drawer lying over it, and only Back closed it */
    @Test
    fun pairingAnotherPcHasTheWholeWindowAndNoDrawerOverIt() {
        start(SIDEWAYS) { it.addPc() }
        assertTrue(bounds("list-pane").isEmpty())
        assertTrue("the drawer is closed", !drawerOpen())
        assertTrue(nodesWithText(activity.getString(R.string.pair_title)).isNotEmpty())
    }

    /** Tablet retest: turned upright, the drawer was open over the screen */
    @Test
    fun turnedUprightTheDrawerIsClosed() {
        LinkStore(app).save(Link("Demo-PC", listOf("127.0.0.1"), 9, "f".repeat(43), "d", "t"))
        val widthDp = mutableStateOf(1244)
        show(device = SIDEWAYS, fontScale = 1f) { a, vm ->
            val turned = android.content.res.Configuration(androidx.compose.ui.platform.LocalConfiguration.current).apply { screenWidthDp = widthDp.value }
            androidx.compose.runtime.CompositionLocalProvider(androidx.compose.ui.platform.LocalConfiguration provides turned) {
                StarkApp(vm, a, shared = null, onSharedDone = {}, focusAsk = 0, onExit = {})
            }
        }
        assertEquals(1, bounds("list-pane").size)
        widthDp.value = 818
        compose.waitForIdle()
        assertTrue(bounds("list-pane").isEmpty())
        assertTrue("the drawer is closed after the turn", !drawerOpen())
        assertEquals("the menu button is back", 1, menuButtons().size)
        // and sideways again: the list, no drawer over the page
        widthDp.value = 1244
        compose.waitForIdle()
        assertEquals(1, bounds("list-pane").size)
        assertEquals("one list", 1, bounds("drawer-new-chat").size)
    }

    @Test
    fun uprightAndOnAPhoneThereIsOnePageWithTheMenu() {
        for (device in listOf(TabletTest.MATEPAD, FLIP5)) {
            start(device)
            assertTrue("$device: no list beside the page", bounds("list-pane").isEmpty())
            assertEquals("$device: the page is the whole window", window(), bounds("page-pane").single().width, 2f)
            assertEquals("$device: the menu button", 1, menuButtons().size)
            close()
        }
    }

    /** The tablet is turned: the page is the same composition, so a chat keeps what is typed in its field */
    @Test
    fun thePageKeepsItsStateWhenTheWindowGetsWideOrNarrow() {
        val wide = mutableStateOf(false)
        val seen = mutableListOf<Any>()
        show(device = SIDEWAYS, fontScale = 1f) { _, _ ->
            TwoPane(wide.value, list = { Text("list") }) {
                val kept = remember { Any() }
                seen += kept
                Text(if (wide.value) "wide" else "narrow")
            }
        }
        wide.value = true
        compose.waitForIdle()
        assertEquals(1, bounds("list-pane").size)
        wide.value = false
        compose.waitForIdle()
        assertTrue(bounds("list-pane").isEmpty())
        assertTrue("composed again: ${seen.size}", seen.size >= 3)
        seen.forEach { assertSame(seen.first(), it) }
    }

    companion object {
        /** The Huawei MatePad Pro of the test held sideways */
        const val SIDEWAYS = "de-w1244dp-h818dp-land-360dpi"
    }
}
