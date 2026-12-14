package com.starkllm.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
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
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.starkllm.app.R

/** An empty chat: Lucy, a hint and three example questions to tap */
@Composable
internal fun EmptyChat(modifier: Modifier, onAsk: (String) -> Unit) {
    val examples = listOf(stringResource(R.string.suggestion_1), stringResource(R.string.suggestion_2), stringResource(R.string.suggestion_3))
    Column(
        modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        if (!isCompactHeight()) Lucy(Modifier.width(120.dp), description = stringResource(R.string.lucy))
        Text(stringResource(R.string.empty_chat_hint), style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center,
            color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 14.dp, bottom = 18.dp))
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
