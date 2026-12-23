package com.starkllm.app.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.starkllm.app.R
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.SourceDocument

/**
 * "Sources of this answer", as the PC's window (frontend/src/components/SourcesModal.jsx): each document the answer used,
 * with its places and the passages word for word. Without passages (an older PC) the names alone, and not the sentence
 * about them. The text is never stored on the phone (data/AnswerSources.kt); a page in the app's own window, so the app
 * lock and its rule against screenshots hold for it.
 */
@Composable
internal fun SourcesPage(sources: AnswerSources, chat: String, onBack: () -> Unit) {
    BackHandler(onBack = onBack)
    val title = stringResource(R.string.sources_title)
    StarkScaffold(topBar = { Bar(chat, onBack = onBack) }) { pad ->
        LazyColumn(
            Modifier.padding(pad).fillMaxSize().semantics { paneTitle = title }.testTag("sources-page"),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            item {
                // the title is part of the page: in the bar it has one line, too little for large text
                Text(title, style = MaterialTheme.typography.titleLarge, modifier = Modifier.semantics { heading() })
                if (sources.hasPassages) Text(stringResource(R.string.sources_note), style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 6.dp))
                if (sources.fromPicture) PhotoCheckNote()
            }
            items(sources.used) { SourceCard(it) }
        }
    }
}

/** Figures read from a photo or a scan: under the first answer about it, and on the page with its sources */
@Composable
internal fun PhotoCheckNote() {
    Row(Modifier.padding(top = 8.dp).testTag("photo-check")) {
        Icon(StarkIcons.PictureText, null, Modifier.padding(top = 1.dp).size(15.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(stringResource(R.string.photo_check), Modifier.padding(start = 6.dp), style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun SourceCard(document: SourceDocument) {
    GlassCard(Modifier.fillMaxWidth().testTag("source")) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row {
                Icon(StarkIcons.Document, null, Modifier.padding(top = 2.dp).size(18.dp), tint = MaterialTheme.colorScheme.primary)
                Text(bidi(document.name), style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.Bold),
                    modifier = Modifier.weight(1f).padding(start = 8.dp).semantics { heading() })
            }
            for (place in document.places) {
                if (place.locator != null) Text(readablePlace(place.locator), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                place.passages.forEach { Passage(it) }
            }
        }
    }
}

/** A passage word for word, in the direction of its own first letter: its bar is on the side it begins */
@Composable
private fun Passage(text: String) {
    val rtl = Bidi.firstStrongRtl(text) ?: (LocalLayoutDirection.current == LayoutDirection.Rtl)
    CompositionLocalProvider(LocalLayoutDirection provides if (rtl) LayoutDirection.Rtl else LayoutDirection.Ltr) {
        Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min)) {
            Box(Modifier.width(3.dp).fillMaxHeight().background(MaterialTheme.colorScheme.outline))
            SelectionContainer(Modifier.weight(1f).padding(start = 10.dp)) {
                Text(text, style = MaterialTheme.typography.bodyMedium.copy(textDirection = if (rtl) TextDirection.Rtl else TextDirection.Ltr),
                    modifier = Modifier.fillMaxWidth().testTag("passage"))
            }
        }
    }
}
