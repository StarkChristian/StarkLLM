package com.starkllm.app.screens

import androidx.compose.runtime.Composable
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.isRoot
import com.starkllm.app.AppViewModel
import com.starkllm.app.Screen
import com.starkllm.app.ScreensTestActivity
import com.starkllm.app.UiState
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.ChatsScreen
import com.starkllm.app.ui.DeadlinesScreen
import com.starkllm.app.ui.DocumentsScreen
import com.starkllm.app.ui.Drawer
import com.starkllm.app.ui.GuideScreen
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.IntroScreen
import com.starkllm.app.ui.LockScreen
import com.starkllm.app.ui.PairScreen
import com.starkllm.app.ui.PrivacyScreen
import com.starkllm.app.ui.SettingsScreen
import com.starkllm.app.ui.ThisPcScreen
import com.starkllm.app.ui.WorkspacesScreen
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import java.io.File

/**
 * The screen-reader check without a person (owner, 31 Dec 2026): every screen of the app, on the phone with a large
 * text, at the largest display and text size, in Persian (right to left) and on a tablet, is walked as TalkBack reads it.
 *
 * Checked on every screen:
 * - everything that can be tapped, switched or typed into says what it is (a text, a description or a field);
 * - everything that can be tapped is at least 24 x 24 dp to see (WCAG 2.2, 2.5.8), or, when smaller, has room
 *   around it: a 24 dp circle on its middle touches no other target (not counted: elements cut by the screen's edge).
 *   Compose itself widens the touch area of anything smaller than 48 x 48 dp to 48 of the app's dp. Sizes are in the
 *   phone's own dp: the app follows a larger display zoom only by half (Theme.dampedDensity), so with a raised zoom its
 *   controls are smaller in the phone's dp. Robolectric's device density is 160 dpi, so the walk sees the strongest
 *   shrinking (an icon button of 40 app dp shows as about 26 dp; on the Flip5 at its zoom about 36 dp);
 * - everything that can be tapped can be touched on at least 48 x 48 dp of the phone, at any display zoom (owner, 31 Dec
 *   2026): the touch area Compose uses for it (and TalkBack reports), not only what is drawn;
 * - no element says the same words twice (a description that repeats its own text), and two elements read one after
 *   the other do not say the same words;
 * - every full screen has a heading (TalkBack's "headings" navigation jumps to the screen's name).
 *
 * What TalkBack would read, in order (top to bottom, then in the reading direction), is written for every screen to
 * build/outputs/screens/a11y/ (CI keeps it with the test reports), so that the order can be read without a phone.
 */
@RunWith(ParameterizedRobolectricTestRunner::class)
class AccessibilityWalkTest(private val setup: Setup) : ScreenTest() {
    class Setup(val name: String, val device: String, val fontScale: Float) {
        override fun toString() = name
    }

    companion object {
        @JvmStatic
        @ParameterizedRobolectricTestRunner.Parameters(name = "{0}")
        fun setups() = listOf(
            Setup("phone", FLIP5, 1.3f),
            Setup("largest", FLIP5_LARGEST, LARGEST_TEXT),
            Setup("persian", FLIP5.replaceFirst("de-", "fa-"), 1.0f),
            Setup("tablet", TabletTest.MATEPAD, 1.0f),
            // the list of chats beside the page (tablet test 2 Jan 2027: the menu and the source row were read on it)
            Setup("tablet-sideways", TwoPaneTest.SIDEWAYS, 1.0f),
        )

        /** Android's smallest touch target, in the phone's dp */
        const val TOUCH_DP = 48f

        /** the touch area Compose gives a node (internal in Compose: what its pointer input and TalkBack use) */
        private val touchBounds = SemanticsNode::class.java.methods.firstOrNull { it.name.startsWith("getTouchBoundsInRoot") }

        /** the smallest target to see (WCAG 2.2, 2.5.8) */
        const val TARGET_DP = 24f
    }

    private val chats = listOf(ChatSummary(7, "Steuerbescheid 2025"), ChatSummary(8, "Stadtwerke Nachzahlung"))

    @Test fun home() = walk("home") { a, vm -> HomeScreen(Demo.state(queue = Demo.queue), vm, a, openDrawer = {}, focusAsk = 0) }
    @Test fun chat() = walk("chat") { a, vm -> ChatScreen(Demo.state().copy(screen = Demo.chat, lines = withSource), vm, Demo.chat, a, openDrawer = {}) }

    /** the answer with the row of its sources under it, which must read as one named button */
    private val withSource = Demo.chatLines.map { l ->
        if (l.role == "assistant") l.copy(sources = AnswerSources(listOf("08-workhub-payment-reminder.pdf (Page 1)"), emptyList())) else l
    }
    @Test fun menu() = walk("menu", fullScreen = false) { _, vm -> Drawer(Demo.state().copy(screen = Demo.chat), vm) {} }
    @Test fun documents() = walk("documents") { _, vm -> DocumentsScreen(Demo.state().copy(screen = Screen.Documents), vm, openDrawer = {}) }
    @Test fun workspaces() = walk("workspaces") { _, vm -> WorkspacesScreen(Demo.state().copy(screen = Screen.Workspaces), vm, openDrawer = {}) }
    @Test fun chatList() = walk("chats") { _, vm -> Screen.Chats(Demo.workspace).let { ChatsScreen(Demo.state().copy(screen = it, chats = chats), vm, it) } }
    @Test fun deadlines() = walk("deadlines") { _, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
    @Test fun thisComputer() = walk("computer") { a, vm -> ThisPcScreen(Demo.state(level = "manage").copy(screen = Screen.ThisPc), vm, a, openDrawer = {}) }
    @Test fun settings() = walk("settings") { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {}) }
    @Test fun privacy() = walk("privacy") { a, vm -> PrivacyScreen(Demo.state(level = "manage").copy(screen = Screen.Privacy), vm, a, openDrawer = {}) }
    @Test fun guide() = walk("guide") { _, _ -> GuideScreen(openDrawer = {}) }
    @Test fun pairing() = walk("pairing") { _, vm -> PairScreen(UiState(screen = Screen.Pair), vm) }
    @Test fun locked() = walk("locked", fullScreen = false) { a, _ -> LockScreen(a) {} }
    @Test fun intro() = walk("intro", fullScreen = false) { _, _ -> IntroScreen {} }

    /** one element as TalkBack sees it (the merged tree) */
    private class Seen(val node: SemanticsNode, val said: String, val actionable: Boolean)

    private fun walk(place: String, fullScreen: Boolean = true, content: @Composable (ScreensTestActivity, AppViewModel) -> Unit) {
        show(device = setup.device, fontScale = setup.fontScale, content = content)
        // the phone's density (the app's own, inside StarkTheme, is lower with a raised display zoom)
        val density = compose.onAllNodes(isRoot()).fetchSemanticsNodes().first().layoutInfo.density.density
        val rtl = activity.resources.configuration.layoutDirection == android.view.View.LAYOUT_DIRECTION_RTL
        val root = compose.onAllNodes(isRoot()).fetchSemanticsNodes().first().boundsInRoot
        val all = compose.onAllNodes(SemanticsMatcher("anything") { true }).fetchSemanticsNodes()
            .filter { it.boundsInRoot.width > 0f && it.boundsInRoot.height > 0f }
        val seen = all.mapNotNull { n ->
            val c = n.config
            val actionable = SemanticsActions.OnClick in c || SemanticsProperties.ToggleableState in c || SemanticsActions.SetText in c
            val said = listOfNotNull(
                c.getOrNull(SemanticsProperties.ContentDescription)?.joinToString(" "),
                c.getOrNull(SemanticsProperties.Text)?.joinToString(" ") { it.text },
                c.getOrNull(SemanticsProperties.EditableText)?.text,
                c.getOrNull(SemanticsProperties.StateDescription),
            ).map { it.trim() }.filter { it.isNotEmpty() }.joinToString(", ")
            if (said.isEmpty() && !actionable) null else Seen(n, said, actionable)
        }
        // what TalkBack reads: top to bottom; in one row, in the reading direction
        val row = 8f * density
        val order = seen.sortedWith(compareBy<Seen>({ (it.node.boundsInRoot.top / row).toInt() }, { if (rtl) -it.node.boundsInRoot.right else it.node.boundsInRoot.left }))

        val findings = mutableListOf<String>()
        for (s in seen.filter { it.actionable }) {
            val c = s.node.config
            if (s.said.isEmpty() && SemanticsProperties.EditableText !in c) findings += "no words: ${where(s.node, density)}"
            val b = s.node.boundsInRoot
            val cut = b.top <= root.top + 1 || b.bottom >= root.bottom - 1 || b.left <= root.left + 1 || b.right >= root.right - 1
            val disabled = SemanticsProperties.Disabled in c
            val touch = (touchBounds ?: error("Compose has no touch bounds any more: check AccessibilityWalkTest")).invoke(s.node) as androidx.compose.ui.geometry.Rect
            val least = TOUCH_DP * density - 1
            if (!cut && !disabled && (touch.width < least || touch.height < least))
                findings += "touch area under 48 dp (${size(touch, density)}): \"${s.said}\" ${where(s.node, density)}"
            val min = TARGET_DP * density - 1
            if (!cut && !disabled && (b.width < min || b.height < min)) {
                // smaller than 24 dp: a 24 dp circle on its middle must not touch another target (WCAG 2.2 spacing)
                val r = TARGET_DP * density / 2
                val crowded = seen.filter { it.actionable && it.node.id != s.node.id }.any { o ->
                    val ob = o.node.boundsInRoot
                    val dx = maxOf(ob.left - b.center.x, 0f, b.center.x - ob.right)
                    val dy = maxOf(ob.top - b.center.y, 0f, b.center.y - ob.bottom)
                    dx * dx + dy * dy < r * r && !ob.contains(b.center)
                }
                if (crowded) findings += "small and crowded (${size(b, density)}): \"${s.said}\" ${where(s.node, density)}"
            }
        }
        for (s in seen) {
            val c = s.node.config
            val desc = c.getOrNull(SemanticsProperties.ContentDescription).orEmpty().map { it.trim() }
            val text = c.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text.trim() }
            if (desc.any { d -> d.isNotEmpty() && d in text }) findings += "said twice: \"${s.said}\" ${where(s.node, density)}"
        }
        order.zipWithNext().filter { (a, b) -> a.said.isNotEmpty() && a.said == b.said && a.node.id != b.node.id }
            .forEach { (a, _) -> findings += "read twice in a row: \"${a.said}\" ${where(a.node, density)}" }
        val headings = compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.Heading), useUnmergedTree = true).fetchSemanticsNodes()
        if (fullScreen && headings.isEmpty()) findings += "no heading"

        val dir = File(System.getProperty("screens.out") ?: "build/outputs/screens", "a11y").apply { mkdirs() }
        File(dir, "${setup.name}-$place.txt").writeText(buildString {
            appendLine("$place, ${setup.name} (${setup.device}, text ${(setup.fontScale * 100).toInt()} %)${if (rtl) ", right to left" else ""}")
            appendLine("findings: ${findings.size}")
            findings.forEach { appendLine("  ! $it") }
            appendLine("read in this order:")
            order.forEachIndexed { i, s ->
                val kind = listOfNotNull(
                    s.node.config.getOrNull(SemanticsProperties.Role)?.toString(),
                    "heading".takeIf { SemanticsProperties.Heading in s.node.config },
                    "tap".takeIf { s.actionable && SemanticsProperties.Role !in s.node.config },
                ).joinToString(" ")
                val dims = if (s.actionable) " ${size(s.node.boundsInRoot, density)}" else ""
                appendLine("  ${i + 1}. ${s.said.ifEmpty { "(nothing)" }}${if (kind.isNotEmpty() || dims.isNotEmpty()) "  [$kind$dims]" else ""}")
            }
        })
        assertTrue("$place (${setup.name}): ${findings.joinToString("; ")}", findings.isEmpty())
    }

    private fun size(b: androidx.compose.ui.geometry.Rect, density: Float) = "${(b.width / density).toInt()} x ${(b.height / density).toInt()} dp"

    private fun where(n: SemanticsNode, density: Float): String {
        val tag = generateSequence(n) { it.parent }.firstNotNullOfOrNull { it.config.getOrNull(SemanticsProperties.TestTag) }
        val b = n.boundsInRoot
        return "at ${(b.left / density).toInt()},${(b.top / density).toInt()} dp${tag?.let { " (tag $it)" } ?: ""}"
    }
}
