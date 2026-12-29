package com.starkllm.app.screens

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.Hello
import com.starkllm.app.data.Home
import com.starkllm.app.data.Link
import com.starkllm.app.data.RecentDocument
import com.starkllm.app.data.Workspace
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.DEFAULT_THEME
import com.starkllm.app.ui.Dates
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.LocalNavigate
import com.starkllm.app.ui.Words
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

/**
 * The pictures of the app for the website (starkllm.com), in its ten languages: the chat with a question about an
 * electricity bill and one about a parcel company's reminder that is a scam, each with its answer (phone-01-chat), and the
 * home screen with deadlines (phone-02-home). Made-up,
 * localized demo data: every person, company, PC and document is fictional. Default theme (Doodle Night), a phone of
 * 1080 x 2340 px. Screenshots: build/outputs/screens/site-<language>-phone-01-chat.png and site-<language>-phone-02-home.png.
 */
class SiteShotsTest : ScreenTest() {
    private val problems = mutableListOf<String>()

    private fun check(name: String) {
        cutTexts().forEach { problems += "$name: cut $it" }
    }

    @Test
    fun chatAndHomeInTenLanguages() = with(SiteDemo) {
        for (site in sites) {
            val base = state(site)
            val chat = Screen.Chat(Workspace(1, site.folder), 7, site.title, Screen.Home, nonce = 1)
            val scam = scams.getValue(site.language)
            val lines = listOf(
                ChatLine("user", site.question),
                ChatLine("assistant", site.answer.format(dueText(site.language)), AnswerSources(site.sources, emptyList())),
                ChatLine("user", scam.question),
                ChatLine("assistant", scam.answer, AnswerSources(listOf("${scam.file} (Page 1)"), emptyList())),
            )
            show(device = device(site), fontScale = 1.15f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) {
                    Box(Modifier.fillMaxSize().padding(top = statusBar)) { ChatScreen(base.copy(screen = chat, lines = lines), vm, chat, a) }
                }
            }
            // both questions and both answers are seen whole: the list did not scroll, the first question is under the title
            val top = with(activity.resources.displayMetrics) { statusBar.value * density }
            val q = nodesWithText(site.question)
            if (q.isEmpty() || q.first().boundsInRoot.top < top) problems += "${site.language}: first question not seen whole"
            if (nodesWithText(scam.question).isEmpty()) problems += "${site.language}: second question not shown"
            if (nodesWithText(site.title).isEmpty()) problems += "${site.language}: title not shown"
            check("${site.language} chat")
            screenshot("site-${site.language}-phone-01-chat")
            close()

            show(device = device(site), fontScale = 1.15f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) {
                    Box(Modifier.fillMaxSize().padding(top = statusBar)) { HomeScreen(base, vm, a, openDrawer = {}, focusAsk = 0) }
                }
            }
            check("${site.language} home")
            screenshot("site-${site.language}-phone-02-home")
            close()
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }
}
