package com.starkllm.app.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.zIndex

/**
 * A wide window (a tablet held sideways, an unfolded foldable, a large window on a desktop): the list and the page are
 * side by side. The list is what the drawer is on a phone (the PC, New chat, search, the chats, the places), always
 * there; the page beside it is the chat or the place that is open. From 840 dp on, Material's "expanded" width; a
 * phone, and a tablet held upright below that, keep the one page with the drawer.
 */
internal const val TWO_PANE_MIN_DP = 840

/** The width of the list beside the page: the widest a drawer is on a phone */
internal val ListPaneWidth = 360.dp

/** True inside the two-pane layout: the list is there already, so the top bars have no menu button */
val LocalTwoPane = compositionLocalOf { false }

/** Is the window wide enough for list and page side by side? The window's width, so half a screen in split view is not */
@Composable
internal fun isWideWindow(): Boolean = LocalConfiguration.current.screenWidthDp >= TWO_PANE_MIN_DP

/**
 * [list] at the start side and [page] beside it when [wide]; only [page] otherwise. In Persian and Arabic the list is
 * on the right (a Row follows the layout direction). [page] stays the same composition when the window gets wide or
 * narrow (the tablet is turned): what is typed in a chat is kept.
 */
@Composable
internal fun TwoPane(wide: Boolean, list: @Composable () -> Unit, page: @Composable () -> Unit) {
    Row(Modifier.fillMaxSize()) {
        if (wide) {
            // above the page: the page's closed drawer lies beside the page, over the list, and hid the list from TalkBack
            Box(Modifier.width(ListPaneWidth).fillMaxHeight().zIndex(1f).testTag("list-pane")) { list() }
            VerticalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        }
        Box(Modifier.weight(1f).fillMaxHeight().clipToBounds().testTag("page-pane")) { page() }
    }
}
