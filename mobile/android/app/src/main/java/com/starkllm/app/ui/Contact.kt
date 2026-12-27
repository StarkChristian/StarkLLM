package com.starkllm.app.ui

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import com.starkllm.app.R

/** StarkLLM's published contact (owner, 26 Dec 2026): reports and questions; the reply comes within [REPLY_DAYS] days */
internal const val CONTACT_ADDRESS = "info@starkllm.com"
internal const val REPLY_DAYS = 14

/**
 * "Questions, or a problem with an answer? Write to info@starkllm.com …": a tap on the sentence opens the phone's mail
 * app with nothing filled in but the address (the user writes what they want); nothing is sent by the app. The whole
 * sentence is one tap target, so TalkBack reads it as one labelled element.
 */
@Composable
internal fun ContactText(modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val sentence = stringResource(R.string.contact_text, CONTACT_ADDRESS, REPLY_DAYS)
    val at = sentence.indexOf(CONTACT_ADDRESS)
    val text = buildAnnotatedString {
        if (at < 0) append(sentence) else {
            append(sentence.substring(0, at))
            // the address reads left to right in every language
            append("\u2066")
            withStyle(SpanStyle(color = MaterialTheme.colorScheme.primary, textDecoration = TextDecoration.Underline)) { append(CONTACT_ADDRESS) }
            append("\u2069")
            append(sentence.substring(at + CONTACT_ADDRESS.length))
        }
    }
    Text(text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier.padding(top = 10.dp).clickable(enabled = at >= 0) {
            try {
                context.startActivity(Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:$CONTACT_ADDRESS")))
            } catch (_: ActivityNotFoundException) {
                // no mail app: the address stays readable on the screen
            }
        }.testTag("contact"))
}
