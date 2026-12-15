package com.starkllm.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.starkllm.app.R

/** Below this height of the empty chat's own room Lucy is left out, so that the hint stays above the question field */
internal val RoomForLucy = 400.dp

/**
 * An empty chat: Lucy, a hint and three example questions to tap. It goes by the room it has, not by the screen: with
 * the keyboard up on a tablet sideways the screen is tall enough for Lucy, but the room above the question field is
 * not, and the hint slid under the field (#572, MatePad, 14 Dec 2026). Without enough room Lucy is left out and the
 * hint is at the top; the examples scroll below it.
 */
@Composable
internal fun EmptyChat(modifier: Modifier, onAsk: (String) -> Unit) {
    val examples = listOf(stringResource(R.string.suggestion_1), stringResource(R.string.suggestion_2), stringResource(R.string.suggestion_3))
    BoxWithConstraints(modifier.fillMaxWidth()) {
        val room = maxHeight
        Column(
            Modifier.fillMaxWidth().heightIn(min = room).verticalScroll(rememberScrollState()).padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            if (!isCompactHeight() && room >= RoomForLucy) Lucy(Modifier.width(120.dp), description = stringResource(R.string.lucy))
            Text(stringResource(R.string.empty_chat_hint), style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center,
                color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 14.dp, bottom = 18.dp).testTag("empty-chat-hint"))
            examples.forEach { example ->
                Surface(
                    onClick = { onAsk(example) },
                    shape = RoundedCornerShape(12.dp),
                    color = glassFill(), border = glassBorder(),
                    modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                ) { Text(example, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp)) }
            }
        }
    }
}
