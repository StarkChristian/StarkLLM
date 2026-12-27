package com.starkllm.app.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.starkllm.app.Screen
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.Workspace
import com.starkllm.app.ui.AttachChoices
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.DEFAULT_THEME
import com.starkllm.app.ui.DeadlinesScreen
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.LocalNavigate
import com.starkllm.app.ui.ThisPcScreen
import com.starkllm.app.ui.TwoPane
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The pictures of the app for the Google Play store page (mobile/android/play/SCREENSHOTS.md), drawn from the app's own
 * screens with the made-up demo data of [SiteDemo]: no device, no computer, no network. Phone pictures 1080 x 1920 (9:16,
 * which Play accepts; a full phone screen of 22:9 it does not), the tablet picture 1920 x 1200 with the list beside the
 * chat. Captions are added afterwards by make-images.js. Screenshots: build/outputs/screens/play-<language>-*.png.
 * Nothing here is uploaded: the owner looks at the pictures first.
 */
class PlayShotsTest : ScreenTest() {
    private val problems = mutableListOf<String>()

    private fun check(name: String) {
        cutTexts().forEach { problems += "$name: cut $it" }
    }

    /** 1080 x 1920 px at 480 dpi */
    private fun phone(qualifiers: String) = "$qualifiers-w360dp-h640dp-port-480dpi"

    /** 1920 x 1200 px at 240 dpi, landscape */
    private fun tablet(qualifiers: String) = "$qualifiers-w1280dp-h800dp-land-240dpi"

    @Test
    fun storePicturesInEveryDemoLanguage() = with(SiteDemo) {
        for (site in sites + storeOnly) {
            val base = state(site)
            val chat = Screen.Chat(Workspace(1, site.folder), 7, site.title, Screen.Home, nonce = 1)
            val lines = listOf(
                ChatLine("user", site.question),
                ChatLine("assistant", site.answer.format(dueText(site.language)), AnswerSources(site.sources, emptyList())),
            )
            val withChat = base.copy(screen = chat, lines = lines)
            val name = "play-${site.language}"

            show(device = phone(site.qualifiers), fontScale = 1.15f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) { ChatScreen(withChat, vm, chat, a) }
            }
            if (nodesWithText(site.question).isEmpty()) problems += "${site.language}: question not shown"
            check("$name chat")
            screenshot("$name-phone-1-chat")
            close()

            show(device = phone(site.qualifiers), fontScale = 1.15f, theme = DEFAULT_THEME) { _, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) {
                    DeadlinesScreen(base.copy(screen = Screen.Deadlines), vm, openDrawer = {})
                }
            }
            check("$name deadlines")
            screenshot("$name-phone-2-deadlines")
            close()

            show(device = phone(site.qualifiers), fontScale = 1.15f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) { HomeScreen(base, vm, a, openDrawer = {}, focusAsk = 0) }
            }
            check("$name home")
            screenshot("$name-phone-3-home")
            close()

            // the add sheet over the chat: take a photo of a letter, pictures, files
            show(device = phone(site.qualifiers), fontScale = 1.15f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) {
                    OverASheet(under = { ChatScreen(withChat, vm, chat, a) }) {
                        AttachChoices(withChat, Workspace(1, site.folder), camera = {}, photos = {}, files = {}, model = {})
                    }
                }
            }
            check("$name add")
            screenshot("$name-phone-4-add")
            close()

            // the list of paired computers shows each one's home address: a store picture shows none, not even a made-up one
            val unaddressed = base.links.map { it.copy(addresses = emptyList()) }
            val noAddress = base.copy(links = unaddressed, link = unaddressed.first())
            show(device = phone(site.qualifiers), fontScale = 1.15f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) {
                    ThisPcScreen(noAddress.copy(screen = Screen.ThisPc), vm, a, openDrawer = {})
                }
            }
            if (nodesWithText("192.168.").isNotEmpty()) problems += "${site.language}: an address is shown on the computer screen"
            if (nodesWithText(RepoFacts.version).isEmpty()) problems += "${site.language}: the computer screen does not show StarkLLM ${RepoFacts.version}"
            if (nodesWithText(RepoFacts.defaultModel).isEmpty()) problems += "${site.language}: the computer screen does not show the model ${RepoFacts.defaultModel}"
            if (nodesWithText("PC").isNotEmpty()) problems += "${site.language}: the computer screen says PC"
            check("$name computer")
            screenshot("$name-phone-5-computer")
            close()

            show(device = tablet(site.qualifiers), fontScale = 1f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) {
                    TwoPane(true, list = { HomeScreen(base, vm, a, openDrawer = {}, focusAsk = 0) }) { ChatScreen(withChat, vm, chat, a) }
                }
            }
            check("$name tablet")
            screenshot("$name-tablet-1-two-pane")
            close()
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }

    /**
     * The add sheet as the phone shows it. Robolectric does not draw a ModalBottomSheet's own window, so its content
     * ([AttachChoices], the same composable the sheet holds) is drawn here on a sheet of the same look: the screen under
     * it dimmed, rounded top corners, the drag handle.
     */
    @Composable
    private fun OverASheet(under: @Composable () -> Unit, content: @Composable () -> Unit) {
        Box(Modifier.fillMaxSize()) {
            under()
            Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.scrim.copy(alpha = 0.32f)))
            Surface(shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp), color = MaterialTheme.colorScheme.surfaceContainer,
                modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth()) {
                Column {
                    Box(Modifier.align(Alignment.CenterHorizontally).padding(vertical = 22.dp).size(32.dp, 4.dp)
                        .background(MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f), RoundedCornerShape(2.dp)))
                    content()
                }
            }
        }
    }
}
