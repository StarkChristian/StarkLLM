package com.starkllm.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.starkllm.app.AnswerReports
import com.starkllm.app.BuildConfig
import com.starkllm.app.R
import com.starkllm.app.data.ChatLine

/** the reasons of a report and their words, in the order shown */
private val REASON_TEXTS = listOf("offensive" to R.string.report_offensive, "wrong" to R.string.report_wrong, "other" to R.string.report_other)

/** "Report" under an answer, "Reported" once it is; opens the sheet to report it or take the report back */
@Composable
internal fun ReportButton(line: ChatLine, question: String?, onReport: (ChatLine, String?, String) -> Unit) {
    var open by remember(line.id) { mutableStateOf(false) }
    val tint = if (line.reported) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant
    TextButton(onClick = { open = true }, contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp), modifier = Modifier.testTag("report-button")) {
        Icon(StarkIcons.Flag, null, Modifier.size(14.dp), tint = tint)
        Text(stringResource(if (line.reported) R.string.report_reported else R.string.report_answer), Modifier.padding(start = 6.dp),
            style = MaterialTheme.typography.labelMedium, color = tint)
    }
    // onSend: wired once StarkLLM has a server for reports (AnswerReports.SEND_TO_STARKLLM); until then never offered
    if (open) ReportSheet(line, question, onClose = { open = false }) { reason, note ->
        open = false
        onReport(line, reason, note)
    }
}

/**
 * Reporting an answer (owner's choice of 26 Dec 2026): why, an optional note, and the answer itself, so the user sees
 * what is reported. The report is kept on the user's computer; nothing is sent anywhere else
 * ([AnswerReports.SEND_TO_STARKLLM] is off). onDone: a reason reports the answer, null takes the report back.
 * onSend (owner, 26 Dec 2026: "opt-in send, showing the exact text before sending"): when given, an unticked "Also
 * send to StarkLLM" shows the exact text, and only that text goes to onSend, after the report is marked. The question
 * before the answer stays out unless the user ticks "Include my question" too (Geek, 26 Dec 2026).
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
internal fun ReportSheet(line: ChatLine, question: String? = null, onClose: () -> Unit, onSend: ((String) -> Unit)? = null, onDone: (String?, String) -> Unit) {
    // a reported answer: the report as it was given, so a new one does not replace it unseen
    var reason by rememberSaveable { mutableStateOf(line.report?.reason) }
    var note by rememberSaveable { mutableStateOf(line.report?.note.orEmpty()) }
    var send by rememberSaveable { mutableStateOf(false) }
    var withQuestion by rememberSaveable { mutableStateOf(false) }
    val sendText = reason?.let { AnswerReports.sendText(line.text, it, note, BuildConfig.VERSION_NAME, question?.takeIf { withQuestion }) }
    ModalBottomSheet(onDismissRequest = onClose, containerColor = MaterialTheme.colorScheme.surfaceContainer) {
        Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).padding(bottom = 20.dp).testTag("report-sheet")) {
            Text(stringResource(R.string.report_title), style = MaterialTheme.typography.titleMedium, modifier = Modifier.semantics { heading() })
            Text(line.text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 6,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.padding(top = 10.dp).fillMaxWidth().clip(RoundedCornerShape(10.dp))
                    .background(MaterialTheme.colorScheme.surfaceContainerHighest).padding(10.dp).testTag("report-quote"))
            Column(Modifier.padding(top = 10.dp).selectableGroup()) {
                REASON_TEXTS.forEach { (key, text) ->
                    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).selectable(selected = reason == key, role = Role.RadioButton) { reason = key }
                        .testTag("report-$key"), verticalAlignment = Alignment.CenterVertically) {
                        RadioButton(selected = reason == key, onClick = null)
                        Text(stringResource(text), Modifier.padding(start = 10.dp), style = MaterialTheme.typography.bodyLarge)
                    }
                }
            }
            OutlinedTextField(note, { note = AnswerReports.cut(it) }, label = { Text(stringResource(R.string.report_note)) },
                minLines = 2, maxLines = 4, modifier = Modifier.fillMaxWidth().padding(top = 6.dp).testTag("report-note"))
            if (onSend != null) {
                Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(top = 6.dp).selectable(selected = send, role = Role.Checkbox) { send = !send }
                    .testTag("report-send-also"), verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(checked = send, onCheckedChange = null)
                    Text(stringResource(R.string.report_send_also), Modifier.padding(start = 10.dp), style = MaterialTheme.typography.bodyLarge)
                }
            }
            if (send && !question.isNullOrBlank()) {
                Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).selectable(selected = withQuestion, role = Role.Checkbox) { withQuestion = !withQuestion }
                    .testTag("report-send-question"), verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(checked = withQuestion, onCheckedChange = null)
                    Text(stringResource(R.string.report_send_question), Modifier.padding(start = 10.dp), style = MaterialTheme.typography.bodyLarge)
                }
            }
            if (send && sendText != null) {
                Text(stringResource(R.string.report_send_preview), style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 4.dp))
                Text(sendText, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 6.dp).fillMaxWidth().clip(RoundedCornerShape(10.dp))
                        .background(MaterialTheme.colorScheme.surfaceContainerHighest).padding(10.dp).testTag("report-send-text"))
            } else if (!send) {
                // "Nothing is sent anywhere else" is true only while Also send is unticked
                Text(stringResource(R.string.report_where), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 10.dp).testTag("report-where"))
            }
            ContactText()
            FlowRow(Modifier.fillMaxWidth().padding(top = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.End),
                verticalArrangement = Arrangement.spacedBy(4.dp)) {
                if (line.reported) TextButton(onClick = { onDone(null, "") }, modifier = Modifier.testTag("report-take-back")) {
                    Text(stringResource(R.string.report_undo))
                }
                Button(onClick = {
                    reason?.let { onDone(it, note) }
                    if (send) sendText?.let { onSend?.invoke(it) }
                }, enabled = reason != null, modifier = Modifier.testTag("report-send")) {
                    Text(stringResource(R.string.report_answer))
                }
            }
        }
    }
}
