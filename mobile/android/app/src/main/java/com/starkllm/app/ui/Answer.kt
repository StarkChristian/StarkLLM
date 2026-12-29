package com.starkllm.app.ui

import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.runtime.withFrameNanos
import android.os.SystemClock
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.clickable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.animation.core.tween
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.FastOutSlowInEasing
import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.pm.PackageManager
import android.net.Uri
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.material.icons.outlined.Info
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.Workspace
import com.starkllm.app.data.LetterWarning
import com.starkllm.app.data.Urgency
import com.starkllm.app.data.letterWarning
import com.starkllm.app.data.documentSummary
import com.starkllm.app.data.openDeadlines
import com.starkllm.app.data.urgencyOf
import java.util.Calendar

// The lines of a chat: questions, answers (chat page F: Lucy above a plain answer), waiting questions, sources.

/** A question of this chat that waits for the PC: shown as asked, with its state and Cancel */
@Composable
internal fun WaitingQuestion(text: String, sending: Boolean, failed: Boolean, interrupted: Boolean, modifier: Modifier, onSendAgain: () -> Unit, onCancel: () -> Unit) {
    Surface(shape = CardShape, color = glassFill(), border = glassBorder(),
        modifier = modifier.fillMaxWidth().testTag("waiting-question")) {
        Row(Modifier.padding(start = 14.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(StarkIcons.Schedule, null, Modifier.size(18.dp), tint = MaterialTheme.colorScheme.primary)
            Column(Modifier.weight(1f).padding(horizontal = 10.dp)) {
                Text(bidi(text), style = MaterialTheme.typography.bodyMedium, maxLines = 3, overflow = TextOverflow.Ellipsis)
                Text(stringResource(when { sending -> R.string.queue_sending; interrupted -> R.string.queue_interrupted; failed -> R.string.queue_failed; else -> R.string.queue_waiting }),
                    style = MaterialTheme.typography.labelMedium,
                    color = if (failed) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
                if (failed && !sending) TextButton(onClick = onSendAgain) { Text(stringResource(R.string.queue_send_again)) }
            }
            if (sending) CircularProgressIndicator(Modifier.padding(14.dp).size(18.dp), strokeWidth = 2.dp)
            else IconButton(onClick = onCancel) { Icon(Icons.Filled.Close, stringResource(R.string.queue_cancel), Modifier.size(18.dp)) }
        }
    }
}

@Composable
internal fun Question(line: ChatLine) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
        Box(Modifier.fillMaxWidth(0.85f), contentAlignment = Alignment.CenterEnd) {
            // chat page F: the question in a quiet tint of the brand colour, its small corner at the end side (left in Arabic and Persian)
            val shape = RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp, bottomStart = 18.dp, bottomEnd = 6.dp)
            Box(Modifier.clip(shape).background(questionBubbleOf(LocalStarkTheme.current)).testTag("question")) {
                SelectionContainer {
                    Text(line.text, style = MaterialTheme.typography.bodyLarge.copy(textDirection = TextDirection.Content), color = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp))
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun Answer(line: ChatLine, photoCheck: Boolean = false, stopping: Boolean = false, onReport: ((ChatLine, String?, String) -> Unit)? = null,
    question: String? = null, onSources: (AnswerSources) -> Unit = {}) {
    val context = LocalContext.current
    // chat page F (owner, 14 Dec 2026): Lucy and her name above the answer, the answer as plain text on the page, the
    // whole width of the column, no bubble
    Column(Modifier.fillMaxWidth().testTag("answer")) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(bottom = 4.dp)) {
            LucyAvatar(22.dp)
            Text("Lucy", style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(start = 7.dp))
        }
        Column(Modifier.fillMaxWidth()) {
            if (line.text.isEmpty() && line.streaming) {
                Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(top = 3.dp)) {
                    TypingDots()
                    Text(stringResource(if (stopping) R.string.answer_stopping else R.string.thinking), Modifier.padding(start = 10.dp), style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            } else {
                SelectionContainer { MarkdownText(line.text, Modifier.fillMaxWidth()) }
            }
            // an answer that is not whole does not look like a whole one
            val note = when {
                line.waiting -> R.string.answer_sent_waiting
                line.failed || line.status == "error" -> R.string.answer_failed
                stopping && line.streaming && line.text.isNotEmpty() -> R.string.answer_stopping
                line.streaming || line.status == null || line.status == "complete" -> null
                line.status == "generating" -> R.string.answer_sent_waiting
                line.status == "stopped" -> R.string.answer_stopped
                line.status == "incomplete" -> R.string.answer_incomplete
                else -> null        // a state of a later PC: nothing is claimed about it
            }
            if (note != null) {
                Text(stringResource(note), color = if (note == R.string.answer_failed) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
                    // TalkBack says that Stop was noted
                    style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 6.dp).semantics { if (note == R.string.answer_stopping) liveRegion = LiveRegionMode.Polite })
            }
            if (line.sources.documents.isNotEmpty()) {
                FlowRow(Modifier.padding(top = 10.dp).clip(RoundedCornerShape(10.dp)).clickable(onClickLabel = stringResource(R.string.sources_title), role = Role.Button) { onSources(line.sources) }.testTag("source-chips"),
                    horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    line.sources.documents.forEach { name ->
                        Surface(shape = RoundedCornerShape(10.dp), color = sourceChipOf(LocalStarkTheme.current),
                            border = androidx.compose.foundation.BorderStroke(1.dp, brand().copy(alpha = 0.22f))) {
                            Row(Modifier.padding(horizontal = 8.dp, vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                                Icon(StarkIcons.Document, null, Modifier.size(13.dp), tint = MaterialTheme.colorScheme.primary)
                                Text(readableSource(name), style = MaterialTheme.typography.labelMedium, maxLines = 4, overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.padding(start = 5.dp).widthIn(max = 220.dp))
                            }
                        }
                    }
                }
            }
            if (photoCheck) PhotoCheckNote()
            if (line.sources.unverifiedQuotes.isNotEmpty()) {
                Column(Modifier.padding(top = 10.dp).fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(AmberBackground).padding(10.dp)) {
                    Row(verticalAlignment = Alignment.Top) {
                        Icon(Icons.Filled.Warning, null, tint = warningColor(), modifier = Modifier.padding(top = 1.dp).size(14.dp))
                        Text(stringResource(R.string.unverified_quotes), Modifier.padding(start = 6.dp), color = warningColor(), style = MaterialTheme.typography.bodySmall)
                    }
                    line.sources.unverifiedQuotes.forEach { q ->
                        Text(Bidi.quoted(q), color = warningColor(), fontStyle = FontStyle.Italic, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 4.dp))
                    }
                }
            }
            if (!line.streaming && line.text.isNotEmpty()) FlowRow(Modifier.padding(top = 2.dp)) {
                val copied = stringResource(R.string.copied)
                TextButton(
                    onClick = {
                        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        clipboard.setPrimaryClip(ClipData.newPlainText("StarkLLM", line.text))
                        Toast.makeText(context, copied, Toast.LENGTH_SHORT).show()
                    },
                    contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp),
                ) {
                    Icon(StarkIcons.Copy, null, Modifier.size(14.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(stringResource(R.string.copy), Modifier.padding(start = 6.dp), style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (line.sources.documents.isNotEmpty()) TextButton(onClick = { onSources(line.sources) }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp),
                    modifier = Modifier.testTag("sources-button")) {
                    Icon(StarkIcons.Document, null, Modifier.size(14.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(stringResource(R.string.sources_title), Modifier.padding(start = 6.dp), style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                // only an answer the PC saved can be reported: the report is kept with it there (ReportAnswer.kt)
                if (onReport != null && line.id != null) ReportButton(line, question, onReport)
            }
        }
    }
}

/** Three dots that rise one after the other while the PC reads the documents */
@Composable
internal fun TypingDots() {
    val motion = rememberInfiniteTransition(label = "dots")
    Row(horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
        repeat(3) { i ->
            val lift by motion.animateFloat(
                0f, 1f,
                infiniteRepeatable(tween(420, delayMillis = i * 140, easing = FastOutSlowInEasing), RepeatMode.Reverse),
                label = "dot$i",
            )
            Box(
                Modifier.offset(y = (-4 * lift).dp).size(7.dp).clip(CircleShape)
                    .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.45f + 0.55f * lift)),
            )
        }
    }
}

/** The question's bubble (chat page F): the brand colour as a quiet tint over the card, the normal text on it */
internal fun questionBubbleOf(t: AppTheme): Color = lerp(t.card, brandOf(t), if (t.light) 0.12f else 0.26f)

// The engine names a source "file (locator)" in English: "letter.pdf (Page 2 (OCR))", "IMG_1.jpg (Image (OCR))",
// "notes.md (Chunk 3)", "talk.m4a (Time 00:01:05)". The locator is shown in the app's language (as on the PC).
private val HOW = Regex("""^(.*?)\s*\((OCR|Vision)\)$""")
private val PAGE = Regex("""^Page (\d+)$""")
private val CHUNK = Regex("""^Chunk (\d+)$""")
private val TIME = Regex("""^Time (\d{2}:\d{2}:\d{2})$""")
private val SLIDE = Regex("""^Slide (\d+)$""")
// the heading of the document, then the number of the piece, which says nothing to a person
private val NAMED = Regex("""^(Sheet|Section|Chapter):? '(.*)'(?: \(chunk \d+\)|,? Chunk \d+)?$""")

@Composable
internal fun readableSource(label: String): String {
    // a name without a locator ("07_rechnung_de.txt") is one isolated piece too: in a right-to-left chip its digits went
    // to the other end ("rechnung_de.txt_07", #652)
    val (name, place) = AnswerSources.parts(label)
    if (place == null) return bidi(label)
    val locale = LocalConfiguration.current.locales[0]
    // in Persian and Arabic the line is right to left and the file name ("Brief.pdf") one isolated piece in it, so its
    // full stop stays where it belongs
    val file = if (Words.rtl(locale)) "\u200F" + Words.isolate(name) else name
    return "$file · " + readablePlace(place)
}

/** The place in a document in the app's words: "Page 2 (OCR)" is "Seite 2, aus dem Bild gelesen" */
@Composable
internal fun readablePlace(locator: String): String {
    val locale = LocalConfiguration.current.locales[0]
    var rest = locator
    val how = HOW.matchEntire(rest)?.let { h ->
        rest = h.groupValues[1]
        stringResource(if (h.groupValues[2] == "OCR") R.string.src_ocr else R.string.src_vision)
    }
    val where = PAGE.matchEntire(rest)?.let { stringResource(R.string.src_page, Words.number(it.groupValues[1], locale)) }
        ?: (if (rest == "Image") stringResource(R.string.src_photo) else null)
        ?: CHUNK.matchEntire(rest)?.let { stringResource(R.string.src_part, Words.number(it.groupValues[1], locale)) }
        ?: TIME.matchEntire(rest)?.let { stringResource(R.string.src_at, Words.digits(it.groupValues[1], locale)) }
        ?: SLIDE.matchEntire(rest)?.let { stringResource(R.string.src_slide, Words.number(it.groupValues[1], locale)) }
        ?: NAMED.matchEntire(rest)?.let {
            stringResource(when (it.groupValues[1]) {
                "Sheet" -> R.string.src_sheet
                "Section" -> R.string.src_section
                else -> R.string.src_chapter
            }, bidi(it.groupValues[2]))
        }
        ?: if (rest == "summary of the whole document") stringResource(R.string.src_summary) else bidi(rest)
    return if (how != null) where + Words.comma(locale) + how else where
}
