package com.starkllm.app.ui

/** One block of an answer: the model writes Markdown (the PC's chat shows it formatted too). */
sealed interface Block {
    data class Heading(val level: Int, val text: String) : Block
    data class Paragraph(val text: String) : Block
    data class Item(val marker: String, val text: String, val depth: Int) : Block
    data class Code(val text: String) : Block
    data class Quote(val text: String) : Block
    data object Rule : Block
    /** [rows] without the header; every row has as many cells as the header */
    data class Table(val header: List<String>, val align: List<Align?>, val rows: List<List<String>>) : Block
    /** what the line under the header asks for ("---:"); nothing: the start of the line */
    enum class Align { START, CENTER, END }
}

private val HEADING = Regex("""^(#{1,6})\s+(.*)$""")
private val BULLET = Regex("""^(\s*)[-*•+]\s+(.*)$""")
private val NUMBERED = Regex("""^(\s*)(\d{1,3})[.)]\s+(.*)$""")
// the line under a table's header: |---|:---:|
private val COLUMNS = Regex("""^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$""")
private val BREAK = Regex("""<br\s*/?>""", RegexOption.IGNORE_CASE)
private val RULE = Regex("""^\s*([-*_])(\s*\1){2,}\s*$""")

/** Splits Markdown into blocks; unfinished text (while the answer streams in) is fine. */
fun parseMarkdown(text: String): List<Block> {
    val out = mutableListOf<Block>()
    val paragraph = StringBuilder()
    fun flush() {
        if (paragraph.isNotBlank()) out += Block.Paragraph(paragraph.toString().trim())
        paragraph.clear()
    }
    val lines = text.replace("\r\n", "\n").split('\n')
    var i = 0
    while (i < lines.size) {
        val line = lines[i]
        when {
            line.trimStart().startsWith("```") -> {
                flush()
                val code = StringBuilder()
                i++
                while (i < lines.size && !lines[i].trimStart().startsWith("```")) {
                    code.append(lines[i]).append('\n')
                    i++
                }
                out += Block.Code(code.toString().trimEnd())
            }
            line.isBlank() -> flush()
            isTable(line, lines.getOrNull(i + 1)) -> {
                flush()
                val header = cells(line)
                val align = cells(lines[i + 1]).map {
                    when {
                        it.startsWith(":") && it.endsWith(":") -> Block.Align.CENTER
                        it.endsWith(":") -> Block.Align.END
                        it.startsWith(":") -> Block.Align.START
                        else -> null
                    }
                }
                val rows = mutableListOf<List<String>>()
                i += 2
                while (i < lines.size && '|' in lines[i]) {
                    val row = cells(lines[i])
                    rows += List(header.size) { row.getOrElse(it) { "" } }
                    i++
                }
                i--
                out += Block.Table(header, align, rows)
            }
            RULE.matches(line) -> { flush(); out += Block.Rule }
            HEADING.matches(line) -> {
                flush()
                val m = HEADING.find(line)!!
                out += Block.Heading(m.groupValues[1].length, m.groupValues[2].trim().trimEnd('#').trim())
            }
            BULLET.matches(line) -> {
                flush()
                val m = BULLET.find(line)!!
                out += Block.Item("•", m.groupValues[2], m.groupValues[1].length / 2)
            }
            NUMBERED.matches(line) -> {
                flush()
                val m = NUMBERED.find(line)!!
                out += Block.Item("${m.groupValues[2]}.", m.groupValues[3], m.groupValues[1].length / 2)
            }
            line.trimStart().startsWith(">") -> { flush(); out += Block.Quote(line.trimStart().removePrefix(">").trim()) }
            else -> paragraph.append(if (paragraph.isEmpty()) line.trim() else " " + line.trim())
        }
        i++
    }
    flush()
    return out
}

/** a header with the line of dashes under it, for as many columns */
private fun isTable(line: String, next: String?): Boolean =
    next != null && '|' in line && '|' in next && COLUMNS.matches(next) && cells(line).size == cells(next).size

/** The cells of a table's line. A "|" inside `code` or written as "\|" belongs to the text */
private fun cells(line: String): List<String> {
    val out = mutableListOf<String>()
    val cell = StringBuilder()
    var code = false
    val text = line.trim().removePrefix("|")
    var i = 0
    while (i < text.length) {
        val c = text[i]
        when {
            c == '\\' && text.getOrNull(i + 1) == '|' -> { cell.append('|'); i++ }
            c == '|' && !code -> { out += cell.toString(); cell.clear() }
            else -> {
                // a single ` without its partner does not swallow the rest of the line
                if (c == '`') code = !code && text.indexOf('`', i + 1) >= 0
                cell.append(c)
            }
        }
        i++
    }
    if (cell.isNotBlank() || !text.endsWith("|")) out += cell.toString()
    return out.map { it.replace(BREAK, "\n").trim() }
}
