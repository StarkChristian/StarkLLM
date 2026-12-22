package com.starkllm.app.data

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull

/** A place in a document ("Page 2", "Chunk 3 (OCR)" as the PC writes it; null: none) and what the answer read there, word for word */
data class SourcePlace(val locator: String?, val passages: List<String> = emptyList())

/** A document an answer used, with its places in the PC's order */
data class SourceDocument(val name: String, val places: List<SourcePlace>)

/**
 * What an answer says about its sources (backend: chat_pipeline/citations.py): the documents it used, and quotations that
 * are not in the documents. [used]: the same documents with their places and passages, for the page "Sources of this
 * answer" (ui/Sources.kt); a PC that saves no passages gives names and places only.
 *
 * The passages come with the chat, from the same call as the answer, so the PC's rules for the answer are theirs too. They
 * are in memory only, as the answer is, and go when the chat is left: nothing here is ever stored on the phone.
 */
data class AnswerSources(
    val documents: List<String>,
    val unverifiedQuotes: List<String>,
    val used: List<SourceDocument> = documentsOf(documents, emptyList()),
    /** the pictures the figures of the answer may come from, as the PC names them (backend: photo_check.py); an older PC sends none */
    val photoCheck: List<String> = emptyList(),
) {
    /** one of its documents was read from a photo or a scan: "Page 2 (OCR)", "Image (Vision)" */
    val fromPicture: Boolean get() = used.any { d -> d.places.any { READ.containsMatchIn("(${it.locator})") } }

    val hasPassages: Boolean get() = used.any { d -> d.places.any { it.passages.isNotEmpty() } }

    companion object {
        val NONE = AnswerSources(emptyList(), emptyList())

        fun from(sources: JsonElement?): AnswerSources {
            val o = sources as? JsonObject ?: return NONE
            // "ws" and "kb" are the documents the answer used; "evidence" also has what was found and not used
            val labels = (o.strings("ws") + o.strings("kb")).filter { it.isNotBlank() }
            val docs = labels.map(::documentName).filter { it.isNotBlank() }.distinct()
            val evidence = (o["evidence"] as? JsonArray).orEmpty().mapNotNull { it as? JsonObject }
            return AnswerSources(docs, o.strings("unverified_quotes"), documentsOf(labels, evidence), o.strings("photo_check").filter { it.isNotBlank() })
        }

        private fun JsonObject.strings(key: String) = (this[key] as? JsonArray).orEmpty().mapNotNull { (it as? JsonPrimitive)?.contentOrNull }
        private fun JsonObject.text(key: String) = (this[key] as? JsonPrimitive)?.contentOrNull

        private val READ = Regex("""\((?:OCR|Vision)\)\)?$""")

        /**
         * The answers that show the line "Read from a picture: please check ...": the first one of the chat about a
         * picture, not every further one, as on the PC (frontend/src/utils/photoCheck.js).
         */
        fun photoCheckRows(lines: List<ChatLine>): Set<Int> {
            val told = mutableSetOf<String>()
            return lines.indices.filterTo(mutableSetOf()) { i ->
                // all its pictures are told with the one line
                lines[i].role != "user" && lines[i].sources.photoCheck.count { told.add(it) } > 0
            }
        }

        private val CHUNK = Regex("""\s*\((Chunk|chunk|Abschnitt)\s*\d+\)\s*$""")
        /** "letter.pdf (Page 2 (OCR))": the file and its place */
        private val LABEL = Regex("""^(.*?\.[A-Za-z0-9]{1,8})\s*\((.*)\)\s*$""")

        /** a label of the PC in its two parts: the file, and the place in it (null: the label names none) */
        fun parts(label: String): Pair<String, String?> =
            LABEL.matchEntire(label.trim())?.let { it.groupValues[1] to it.groupValues[2].trim() } ?: (label.trim() to null)

        /** "folder/report.pdf (Chunk 3)" -> "report.pdf": the source line names documents, not search passages */
        fun documentName(label: String): String {
            // only the file loses its folder: a heading or a sheet in the place may have a "/" of its own
            val (file, place) = parts(label)
            val name = withoutFolder(file)
            return CHUNK.replace(if (place == null) name else "$name ($place)", "").trim()
        }

        private fun withoutFolder(file: String) = file.substringAfterLast('/').substringAfterLast('\\')

        /**
         * The documents behind [labels], each once, in their order. A label without evidence (an older PC, or the summary
         * of a whole document) keeps its name and place, so no document of the source line is missing. Two documents of
         * the same name in different folders stay two.
         */
        private fun documentsOf(labels: List<String>, evidence: List<JsonObject>): List<SourceDocument> {
            val found = LinkedHashMap<String, Pair<String, MutableList<SourcePlace>>>()
            for (label in labels.distinct()) {
                val e = evidence.firstOrNull { it.text("ui") == label } ?: evidence.firstOrNull { it.text("label") == label }
                val file = e?.text("file")?.takeIf { it.isNotBlank() }
                // the file's own name may have no ending, or a bracket: the PC says where it ends
                val (name, place) = if (file != null && label.startsWith(file)) file to inBrackets(label.substring(file.length)) else parts(label)
                val passages = e?.strings("passages").orEmpty().filter { it.isNotBlank() }
                val bare = withoutFolder(name)
                val key = if (e == null) bare else listOf(name, e.text("scope"), e.text("document_id")).joinToString("|")
                // a label without evidence says only the name: it joins the document of that name, if there is one
                val known = found[key] ?: if (e == null) found.values.firstOrNull { it.first == bare } else found[bare]
                val document = known ?: (bare to mutableListOf<SourcePlace>()).also { found[key] = it }
                document.second += SourcePlace(place, passages)
            }
            return found.values.filter { it.first.isNotBlank() }.map { (name, places) -> SourceDocument(name, places) }
        }

        private fun inBrackets(rest: String): String? =
            rest.trim().takeIf { it.length > 2 && it.startsWith("(") && it.endsWith(")") }?.let { it.substring(1, it.length - 1).trim() }
    }
}
