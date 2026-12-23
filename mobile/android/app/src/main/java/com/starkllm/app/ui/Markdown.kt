package com.starkllm.app.ui

import androidx.compose.ui.text.style.TextDirection
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.height
import androidx.compose.material3.HorizontalDivider
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp

/** **bold**, *italic* / _italic_ and `code` inside a line */
fun inline(text: String, codeBackground: Color): AnnotatedString = buildAnnotatedString {
    var i = 0
    while (i < text.length) {
        val c = text[i]
        when {
            text.startsWith("**", i) || text.startsWith("__", i) -> {
                val mark = text.substring(i, i + 2)
                val end = text.indexOf(mark, i + 2)
                if (end > i + 2) {
                    withStyle(SpanStyle(fontWeight = FontWeight.SemiBold)) { append(inline(text.substring(i + 2, end), codeBackground)) }
                    i = end + 2
                } else { append(mark); i += 2 }
            }
            c == '`' -> {
                val end = text.indexOf('`', i + 1)
                if (end > i + 1) {
                    withStyle(SpanStyle(fontFamily = FontFamily.Monospace, background = codeBackground)) { append(text.substring(i + 1, end)) }
                    i = end + 1
                } else { append(c); i++ }
            }
            (c == '*' || c == '_') && i + 1 < text.length && !text[i + 1].isWhitespace() &&
                (i == 0 || !text[i - 1].isLetterOrDigit()) -> {
                val end = text.indexOf(c, i + 1)
                if (end > i + 1 && !text[end - 1].isWhitespace()) {
                    withStyle(SpanStyle(fontStyle = FontStyle.Italic)) { append(text.substring(i + 1, end)) }
                    i = end + 1
                } else { append(c); i++ }
            }
            else -> { append(c); i++ }
        }
    }
}

@Composable
fun MarkdownText(text: String, modifier: Modifier = Modifier) {
    val codeBg = MaterialTheme.colorScheme.surfaceVariant
    // each block in the direction of its own first letter (#652, as the iOS app): an English answer in the Persian
    // interface stays left to right, with its bullets on the left; a block of digits only follows the answer
    val answerRtl = Bidi.answerRtl(text, LocalLayoutDirection.current == LayoutDirection.Rtl)
    // every block takes the full width, so it is aligned by its own direction: a short German answer starts on the
    // left in the Persian interface too, with or without source chips under it
    // parsed again only when the text changes, not on every recomposition of the screen around it
    val blocks = remember(text) { parseMarkdown(text) }
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        for (block in blocks) {
            val rtl = when (block) {
                is Block.Heading -> Bidi.blockRtl(block.text, answerRtl)
                is Block.Paragraph -> Bidi.blockRtl(block.text, answerRtl)
                is Block.Item -> Bidi.blockRtl(block.text, answerRtl)
                is Block.Quote -> Bidi.blockRtl(block.text, answerRtl)
                is Block.Code -> false          // code reads left to right
                is Block.Table -> tableRtl(block, answerRtl)
                Block.Rule -> answerRtl
            }
            val body = MaterialTheme.typography.bodyLarge.copy(textDirection = if (rtl) TextDirection.Rtl else TextDirection.Ltr)
            CompositionLocalProvider(LocalLayoutDirection provides if (rtl) LayoutDirection.Rtl else LayoutDirection.Ltr) {
                MarkdownBlock(block, body, codeBg)
            }
        }
    }
}

@Composable
private fun MarkdownBlock(block: Block, body: TextStyle, codeBg: Color) {
    when (block) {
        is Block.Heading -> Text(
            inline(block.text, codeBg),
            style = (if (block.level <= 2) MaterialTheme.typography.titleMedium else MaterialTheme.typography.titleSmall).copy(textDirection = body.textDirection),
            modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
        )
        is Block.Paragraph -> Text(inline(block.text, codeBg), style = body, modifier = Modifier.fillMaxWidth().testTag("answer-paragraph"))
        is Block.Item -> Row(Modifier.fillMaxWidth().padding(start = (block.depth * 16).dp).testTag("answer-item")) {
            Text(block.marker, style = body, color = MaterialTheme.colorScheme.primary, modifier = Modifier.width(if (block.marker == "\u2022") 16.dp else 24.dp))
            Text(inline(block.text, codeBg), style = body, modifier = Modifier.weight(1f))
        }
        is Block.Code -> Text(
            block.text,
            style = MaterialTheme.typography.bodyMedium.copy(fontFamily = FontFamily.Monospace, textDirection = TextDirection.Ltr),
            softWrap = false,
            modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp)).background(codeBg)
                .horizontalScroll(rememberScrollState()).padding(10.dp),
        )
        is Block.Quote -> Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min)) {
            Box(Modifier.width(3.dp).fillMaxHeight().background(MaterialTheme.colorScheme.outline))
            Text(inline(block.text, codeBg), style = body, fontStyle = FontStyle.Italic, modifier = Modifier.weight(1f).padding(start = 10.dp))
        }
        is Block.Table -> AnswerTable(block, body, codeBg)
        Block.Rule -> HorizontalDivider(Modifier.padding(vertical = 4.dp))
    }
}
