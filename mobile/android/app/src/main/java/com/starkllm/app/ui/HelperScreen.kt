package com.starkllm.app.ui

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.starkllm.app.AppViewModel
import com.starkllm.app.BuildConfig
import com.starkllm.app.HelperResult
import com.starkllm.app.R
import com.starkllm.app.UiState
import com.starkllm.app.data.Helper
import com.starkllm.app.data.HelperCatalog

/**
 * "Help with this phone" (docs/phone-helper.md): the user writes or says what is wrong; the PC's local model, or the
 * keywords on the phone, choose an entry of the fixed list; the screen shows the steps and one button that opens that
 * page of the Android settings. The user does every tap; nothing is read from the phone but its name and Android version.
 */
@Composable
internal fun HelperScreen(state: UiState, vm: AppViewModel, openDrawer: () -> Unit, look: Boolean = BuildConfig.LOOK_WITH_ME && state.lookWithMe) {
    val context = LocalContext.current
    val locale = LocalConfiguration.current.locales[0]
    val helper = remember { Helper.of(context) }
    var text by rememberSaveable { mutableStateOf("") }
    val dictation = remember { Dictation(context) }
    var recording by remember { mutableStateOf(false) }
    DisposableEffect(dictation) { onDispose { dictation.cancel() } }
    val micPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {}
    LaunchedEffect(state.dictated) {
        state.dictated?.let {
            text = it.trim()
            vm.dictationTaken()
        }
    }
    val find = { if (text.isNotBlank() && !state.helper.busy) vm.helperFind(text) }
    StarkScaffold(topBar = { Bar(stringResource(R.string.nav_helper), onMenu = openDrawer) }) { pad ->
        Column(
            Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(stringResource(R.string.helper_intro), style = MaterialTheme.typography.bodyLarge)
            Row(verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = text,
                    onValueChange = { text = it.take(500) },
                    placeholder = { Text(stringResource(R.string.helper_field)) },
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                    keyboardActions = KeyboardActions(onSearch = { find() }),
                    minLines = 2,
                    modifier = Modifier.weight(1f).testTag("helper-field"),
                )
                // the PC's speech model writes what was said (as in a chat); only with a PC
                if (state.hello != null) {
                    IconButton(
                        onClick = {
                            if (recording) {
                                recording = false
                                dictation.stop()?.let { vm.transcribe(it, "dictation.ogg", "audio/ogg") }
                            } else if (ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                                micPermission.launch(Manifest.permission.RECORD_AUDIO)
                            } else if (dictation.start()) {
                                recording = true
                            } else {
                                vm.say(R.string.dictation_unavailable)
                            }
                        },
                        modifier = Modifier.padding(start = 4.dp),
                    ) {
                        Box(
                            Modifier.size(40.dp).clip(CircleShape).background(if (recording) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.surfaceContainer),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(StarkIcons.Mic, stringResource(R.string.helper_speak), Modifier.size(20.dp),
                                tint = if (recording) MaterialTheme.colorScheme.onError else MaterialTheme.colorScheme.onSurface)
                        }
                    }
                }
            }
            Button(onClick = find, enabled = text.isNotBlank() && !state.helper.busy, modifier = Modifier.fillMaxWidth().testTag("helper-find")) {
                if (state.helper.busy || state.transcribing) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                else Text(stringResource(R.string.helper_find))
            }
            when (val r = state.helper.result) {
                null -> Unit
                HelperResult.Scam -> ScamCard()
                is HelperResult.NotFound -> {
                    r.note?.let { Note(stringResource(it)) }
                    Note(stringResource(R.string.helper_none), tag = "helper-none")
                }
                is HelperResult.Found -> {
                    r.note?.let { Note(stringResource(it)) }
                    TaskCards(helper, r, Helper.language(locale), vm)
                }
            }
            // "Look with me" (experimental): only in builds that have it and after the user turned it on in the settings
            if (look) {
                val found = (state.helper.result as? HelperResult.Found)?.let { helper.texts.text(it.id, Helper.language(locale))?.title }
                LookCard(state, vm, goal = text.ifBlank { found.orEmpty() })
            }
            Text(
                stringResource(R.string.helper_device, "${Build.MANUFACTURER.orEmpty()} ${Build.MODEL.orEmpty()}".trim(), Words.number(Build.VERSION.RELEASE.orEmpty(), locale)),
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("helper-device"),
            )
            Text(stringResource(R.string.helper_never), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun TaskCards(helper: Helper, r: HelperResult.Found, language: String, vm: AppViewModel) {
    val context = LocalContext.current
    val t = helper.texts.text(r.id, language) ?: return
    val canOpen = remember(r.id) { HelperCatalog.candidates(r.id).isNotEmpty() }
    // the page did not open on this phone: the words stay, the button goes
    var noPage by remember(r.id) { mutableStateOf(false) }
    Text(t.title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.testTag("helper-title"))
    Text(
        stringResource(if (r.byPc) R.string.helper_by_pc else R.string.helper_by_words),
        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("helper-source"),
    )
    val steps = if (canOpen && !noPage) listOf(stringResource(R.string.helper_step_open), t.hint, stringResource(R.string.helper_step_back)) else listOf(t.hint)
    val locale = LocalConfiguration.current.locales[0]
    steps.forEachIndexed { i, step ->
        Surface(shape = CardShape, color = MaterialTheme.colorScheme.surfaceContainer, modifier = Modifier.fillMaxWidth().testTag("helper-step")) {
            Row(Modifier.padding(12.dp), verticalAlignment = Alignment.Top) {
                // grows with the text size: the number is never cut
                Box(Modifier.defaultMinSize(28.dp, 28.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primaryContainer).padding(horizontal = 8.dp, vertical = 2.dp), contentAlignment = Alignment.Center) {
                    Text(Words.number((i + 1).toString(), locale), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onPrimaryContainer)
                }
                Text(step, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(start = 12.dp).weight(1f))
            }
        }
    }
    if (canOpen && !noPage) {
        Button(onClick = { if (HelperCatalog.open(context, r.id) == null) noPage = true }, modifier = Modifier.fillMaxWidth().testTag("helper-open")) {
            Text(stringResource(R.string.helper_open))
        }
    } else if (noPage) {
        Note(stringResource(R.string.helper_no_page), tag = "helper-no-page")
    }
    if (r.others.isNotEmpty()) {
        Text(stringResource(R.string.helper_others), style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(top = 4.dp))
        r.others.forEach { id ->
            helper.texts.text(id, language)?.let { other ->
                TextButton(onClick = { vm.helperChoose(id) }, modifier = Modifier.testTag("helper-other")) { Text(other.title) }
            }
        }
    }
}

@Composable
private fun ScamCard() {
    Surface(shape = CardShape, color = MaterialTheme.colorScheme.errorContainer, modifier = Modifier.fillMaxWidth().testTag("helper-scam")) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(stringResource(R.string.helper_scam_title), style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onErrorContainer)
            Text(stringResource(R.string.helper_scam), style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onErrorContainer)
        }
    }
}

@Composable
private fun Note(text: String, tag: String = "helper-note") {
    Surface(shape = CardShape, color = MaterialTheme.colorScheme.surfaceContainer, modifier = Modifier.fillMaxWidth().testTag(tag)) {
        Text(text, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(12.dp))
    }
}
