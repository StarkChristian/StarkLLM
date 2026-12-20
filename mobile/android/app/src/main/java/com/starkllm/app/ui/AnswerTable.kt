package com.starkllm.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.CollectionInfo
import androidx.compose.ui.semantics.CollectionItemInfo
import androidx.compose.ui.semantics.collectionInfo
import androidx.compose.ui.semantics.collectionItemInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp

private val SPACES = Regex("\\s+")

/** A cell reads in the direction of most of its words ("Stadtwerke" in front of an Arabic sentence does not turn it) */
internal fun cellRtl(cell: String, tableRtl: Boolean): Boolean {
    val words = cell.split(SPACES).mapNotNull(Bidi::firstStrongRtl)
    val rtl = words.count { it }
    return if (rtl * 2 == words.size) words.firstOrNull() ?: tableRtl else rtl * 2 > words.size
}

/**
 * Which side a table's columns begin on: where its headings and its sentences read (a tie: the answer's side). Short
 * cells do not count: names, "52,40 EUR" and dates are Latin in an Arabic table too, and there are often more of them.
 */
internal fun tableRtl(table: Block.Table, answerRtl: Boolean): Boolean {
    val telling = table.header + table.rows.flatten().filter { it.split(SPACES).count { w -> w.any(Char::isLetter) } >= 3 }
    val votes = telling.filter { it.any(Char::isLetter) }.map { cellRtl(it, answerRtl) }
    val rtl = votes.count { it }
    return if (rtl * 2 == votes.size) answerRtl else rtl * 2 > votes.size
}

/**
 * How wide each column is: as wide as its text when all fit in [room]. Else the wide columns wrap, each with a part of the
 * room that is left, but none gets narrower than [least] (its longest word). When even that does not fit, the table is
 * wider than the screen and is moved sideways; a column is then at most [most] wide, or as wide as its longest word.
 */
internal fun columnWidths(natural: List<Int>, least: List<Int>, room: Int, most: Int): List<Int> {
    if (natural.sum() <= room) return natural
    val small = natural.zip(least) { n, l -> minOf(n, l) }
    val left = room - small.sum()
    if (left < 0) return natural.zip(small) { n, s -> maxOf(s, minOf(n, most)) }
    val wish = natural.zip(small) { n, s -> (n - s).toLong() }
    return small.zip(wish) { s, w -> s + (left * w / wish.sum()).toInt() }
}

/** The layout direction around it is the table's ([tableRtl]); every cell's text has its own */
@Composable
internal fun AnswerTable(table: Block.Table, body: TextStyle, codeBg: Color) {
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    val line = MaterialTheme.colorScheme.outlineVariant
    val small = MaterialTheme.typography.bodyMedium
    val shape = RoundedCornerShape(10.dp)
    val columns = table.header.size
    val lines = listOf(table.header) + table.rows
    BoxWithConstraints(Modifier.fillMaxWidth().testTag("answer-table")) {
        val density = LocalDensity.current
        val room = with(density) { maxWidth.roundToPx() }
        // a column of single letters would be whole, but not readable
        val narrow = with(density) { (small.fontSize * 5).roundToPx() }
        Layout(
            modifier = Modifier.horizontalScroll(rememberScrollState()).clip(shape).border(BorderStroke(1.dp, line), shape)
                .semantics { collectionInfo = CollectionInfo(lines.size, columns) },
            content = {
                lines.forEachIndexed { r, cells ->
                    cells.forEachIndexed { c, cell ->
                        Text(
                            inline(cell, codeBg),
                            style = small.copy(
                                fontWeight = if (r == 0) FontWeight.SemiBold else small.fontWeight,
                                textDirection = if (cellRtl(cell, rtl)) TextDirection.Rtl else TextDirection.Ltr,
                                // all cells of a column stand at the same edge, whatever their own direction is
                                textAlign = when (table.align.getOrNull(c)) {
                                    Block.Align.CENTER -> TextAlign.Center
                                    Block.Align.END -> if (rtl) TextAlign.Left else TextAlign.Right
                                    else -> if (rtl) TextAlign.Right else TextAlign.Left
                                },
                            ),
                            color = body.color,
                            modifier = Modifier.background(if (r == 0) codeBg else Color.Transparent)
                                .drawBehind { if (r > 0) drawLine(line, Offset.Zero, Offset(size.width, 0f), 1.dp.toPx()) }
                                .padding(horizontal = 10.dp, vertical = 7.dp)
                                .semantics { collectionItemInfo = CollectionItemInfo(r, 1, c, 1) },
                        )
                    }
                }
            },
        ) { cells, _ ->
            val natural = List(columns) { c -> lines.indices.maxOf { r -> cells[r * columns + c].maxIntrinsicWidth(Constraints.Infinity) } }
            val words = List(columns) { c -> lines.indices.maxOf { r -> cells[r * columns + c].minIntrinsicWidth(Constraints.Infinity) } }
            val widths = columnWidths(natural, words.map { maxOf(it, narrow) }, room, most = room * 3 / 5)
            val heights = lines.indices.map { r -> widths.indices.maxOf { c -> cells[r * columns + c].maxIntrinsicHeight(widths[c]) } }
            val placed = cells.mapIndexed { i, cell -> cell.measure(Constraints.fixed(widths[i % columns], heights[i / columns])) }
            layout(widths.sum(), heights.sum()) {
                var y = 0
                for (r in lines.indices) {
                    var x = 0
                    for (c in widths.indices) {
                        placed[r * columns + c].placeRelative(x, y)
                        x += widths[c]
                    }
                    y += heights[r]
                }
            }
        }
    }
}
