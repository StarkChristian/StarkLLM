package com.starkllm.app.ui

import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import com.starkllm.app.R

/** Below this height of the empty chat's own room Lucy is left out, so that the hint stays above the question field */
internal val RoomForLucy = 400.dp

/**
 * An empty chat: Lucy, a hint and three example questions to tap. It goes by the room it has, not by the screen: with
 * the keyboard up on a tablet sideways the screen is tall enough for Lucy, but the room above the question field is
 * not, and the hint slid under the field (#572, MatePad, 14 Dec 2026). Without enough room Lucy is left out and the
 * hint is at the top. Only the examples that fit whole are shown: a half example cut by the question field looked
 * broken (tablet round 15 Dec 2026, en and fa, keyboard up).
 */
@Composable
internal fun EmptyChat(modifier: Modifier, onAsk: (String) -> Unit) {
    val examples = listOf(stringResource(R.string.suggestion_1), stringResource(R.string.suggestion_2), stringResource(R.string.suggestion_3))
    BoxWithConstraints(modifier.fillMaxWidth()) {
        // large text with the keyboard open: not even the hint fits, so it scrolls instead of going on under the field
        if (maxHeight < 150.dp * LocalDensity.current.fontScale.coerceAtLeast(1f)) {
            Text(stringResource(R.string.empty_chat_hint), style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 8.dp).testTag("empty-chat-hint"))
            return@BoxWithConstraints
        }
        val withLucy = !isCompactHeight() && maxHeight >= RoomForLucy
        WholeItemsColumn(Modifier.fillMaxWidth().fillMaxHeight().padding(24.dp), fixed = if (withLucy) 2 else 1) {
            if (withLucy) Lucy(Modifier.width(120.dp), description = stringResource(R.string.lucy))
            Text(stringResource(R.string.empty_chat_hint), style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center,
                color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 14.dp, bottom = 18.dp).testTag("empty-chat-hint"))
            examples.forEach { example ->
                Surface(
                    onClick = { onAsk(example) },
                    shape = RoundedCornerShape(12.dp),
                    color = glassFill(), border = glassBorder(),
                    modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp).testTag("example-question"),
                ) { Text(example, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp)) }
            }
        }
    }
}

/**
 * A centred column that shows the first [fixed] items always and of the others only those that fit whole in its
 * height, in order; the rest are not placed (and not shown or read out).
 */
@Composable
private fun WholeItemsColumn(modifier: Modifier, fixed: Int, content: @Composable () -> Unit) {
    Layout(content, modifier) { measurables, constraints ->
        val free = constraints.copy(minWidth = 0, minHeight = 0, maxHeight = Constraints.Infinity)
        val placeables = measurables.map { it.measure(free) }
        var used = 0
        val shown = placeables.withIndex().takeWhile { (i, p) -> (i < fixed || used + p.height <= constraints.maxHeight).also { if (it) used += p.height } }.map { it.value }
        layout(constraints.maxWidth, constraints.maxHeight) {
            var y = ((constraints.maxHeight - used) / 2).coerceAtLeast(0)
            shown.forEach { p -> p.placeRelative((constraints.maxWidth - p.width) / 2, y); y += p.height }
        }
    }
}
