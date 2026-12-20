package com.starkllm.app

import com.starkllm.app.data.ApiException
import com.starkllm.app.data.StarkApi
import com.starkllm.app.data.dictationKept
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import java.util.Locale

/**
 * Dictation, the part of [AppViewModel] for it: the PC writes a recording down in one of the languages the user speaks,
 * and once more in another one when the user asks for it (docs/dictation-languages.md). The phone keeps no recording.
 * [launch] runs something for the PC in use: it ends when the phone changes to another PC.
 */
internal class PhoneDictation(
    private val state: MutableStateFlow<UiState>,
    private val api: () -> StarkApi?,
    private val phoneLanguages: () -> List<String>,
    private val launch: (suspend CoroutineScope.() -> Unit) -> Job,
    private val failed: (Exception) -> Unit,
) {
    fun transcribe(audio: ByteArray, fileName: String, mime: String) {
        val a = api() ?: return
        launch {
            state.update { it.copy(transcribing = true, notice = null) }
            try {
                val heard = a.transcribe(audio, fileName, mime, Locale.getDefault().language, phoneLanguages()).let { it.copy(text = it.text.trim()) }
                if (heard.text.isEmpty()) {
                    state.update { it.copy(info = Info(if (heard.reason == "unclear") R.string.dictation_unclear else R.string.dictation_empty)) }
                } else {
                    // the microphone is only there while the field is empty: the dictation before was thrown away
                    state.value.dictation?.id?.let { done(it, kept = false) }
                    state.update { it.copy(dictated = heard.text, dictation = heard.takeIf { h -> h.id != null }) }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                failed(e)
            } finally {
                state.update { it.copy(transcribing = false) }
            }
        }
    }

    /** the text is in the input field */
    fun taken() = state.update { it.copy(dictated = null) }

    /** The same recording, written down in another of the user's languages */
    fun again(language: String) {
        val a = api() ?: return
        val id = state.value.dictation?.id ?: return
        if (state.value.rewriting) return
        launch {
            state.update { it.copy(rewriting = true) }
            try {
                val text = a.transcribeAgain(id, language).text.trim()
                if (text.isEmpty()) state.update { it.copy(info = Info(R.string.dictation_unclear)) }
                else state.update { it.writtenAgain(id, language, text) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                // 410: the PC keeps a recording for two minutes
                if ((e as? ApiException)?.detail?.startsWith("410") == true) {
                    keep()
                    state.update { it.copy(info = Info(R.string.dictation_gone)) }
                } else failed(e)
            } finally {
                state.update { it.copy(rewriting = false) }
            }
        }
    }

    /** the new text took the place of the old one */
    fun againTaken() = state.update { it.copy(redictated = null) }

    /** "Keep": the offer goes; the PC is still told when the text is sent */
    fun keep() = state.update { it.copy(dictation = it.dictation?.copy(alternatives = emptyList())) }

    /** The question goes out: the PC may drop the recording */
    fun sent(question: String) {
        val said = state.value.dictation ?: return
        state.update { it.copy(dictation = null, redictated = null) }
        said.id?.let { done(it, dictationKept(question, said.text)) }
    }

    private fun done(id: String, kept: Boolean) {
        val a = api() ?: return
        launch {
            try {
                a.dictationDone(id, kept)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                // the PC drops the recording by itself after two minutes
                android.util.Log.i("StarkLLM", "dictation: the PC was not told that the text was sent")
            }
        }
    }
}

/** The recording [id] written down again in [language]; nothing changes when its text was sent meanwhile */
internal fun UiState.writtenAgain(id: String, language: String, text: String): UiState {
    val said = dictation?.takeIf { it.id == id } ?: return this
    val others = (listOfNotNull(said.language) + said.alternatives).distinct().filter { it != language }
    return copy(redictated = said.text to text,
        dictation = said.copy(text = text, language = language, alternatives = others))
}
