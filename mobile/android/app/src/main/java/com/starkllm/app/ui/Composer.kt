package com.starkllm.app.ui

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.border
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
import androidx.compose.ui.draw.alpha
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
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.TextFieldValue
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
import com.starkllm.app.offersWebSearch
import com.starkllm.app.online
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.Workspace
import com.starkllm.app.data.LetterWarning
import com.starkllm.app.data.Urgency
import com.starkllm.app.data.Transcription
import com.starkllm.app.data.dictationKept
import com.starkllm.app.data.letterWarning
import com.starkllm.app.data.replaceDictated
import com.starkllm.app.data.documentSummary
import com.starkllm.app.data.openDeadlines
import com.starkllm.app.data.urgencyOf
import java.util.Calendar
import java.util.Locale

// ---- the input: attach, dictate, send

/**
 * The PC was not sure between two of the user's languages, or heard one the user did not name there: what it took, and
 * the same recording in another one. The buttons go to the next line where there is no room (large text, long names).
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun DictationOffer(said: Transcription, rewriting: Boolean, vm: AppViewModel) {
    val here = LocalConfiguration.current.locales[0]
    fun name(code: String) = Locale.forLanguageTag(code).getDisplayLanguage(here).ifBlank { code }
    FlowRow(Modifier.fillMaxWidth().padding(horizontal = 16.dp).testTag("dictation-offer"), verticalArrangement = Arrangement.Center) {
        Text(stringResource(R.string.dictation_written_as, name(said.language.orEmpty())), style = MaterialTheme.typography.labelLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.align(Alignment.CenterVertically).padding(end = 4.dp).semantics { liveRegion = LiveRegionMode.Polite })
        said.alternatives.take(2).forEach { code ->
            TextButton(onClick = { vm.dictation.again(code) }, enabled = !rewriting) { Text(stringResource(R.string.dictation_change_to, name(code))) }
        }
        TextButton(onClick = vm.dictation::keep, enabled = !rewriting) { Text(stringResource(R.string.dictation_keep)) }
    }
}

@Composable
internal fun InputBar(
    state: UiState,
    vm: AppViewModel,
    activity: FragmentActivity,
    value: String,
    onChange: (String) -> Unit,
    target: Workspace?,
    onSend: () -> Unit,
    focus: FocusRequester? = null,
    maxLines: Int = 6,
) {
    val context = LocalContext.current
    var sheet by remember { mutableStateOf(false) }
    var recording by remember { mutableStateOf(false) }
    val dictation = remember { Dictation(context) }
    // leaving the screen while the button is held: the recorder is released, not left holding the microphone
    DisposableEffect(dictation) { onDispose { dictation.cancel() } }
    val haptics = LocalHapticFeedback.current
    var micDenied by remember { mutableStateOf(false) }
    val micPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted -> if (!granted) micDenied = true }
    val holdHint = stringResource(R.string.hold_to_talk)
    LaunchedEffect(state.dictated) {
        state.dictated?.let {
            onChange(listOf(value.trim(), it).filter { s -> s.isNotEmpty() }.joinToString(" "))
            vm.dictation.taken()
        }
    }
    LaunchedEffect(state.redictated) {
        state.redictated?.let { (before, after) ->
            onChange(replaceDictated(value, before, after))
            vm.dictation.againTaken()
        }
    }
    Column {
        // only beside the field that has the dictated text: not in another chat, not after it was deleted
        state.dictation?.takeIf { it.offersOther && dictationKept(value, it.text) }?.let { DictationOffer(it, state.rewriting, vm) }
        if (state.uploading || state.transcribing) {
            SendingLine(state, vm)
        }
        (state.screen as? Screen.Chat)?.let { state.attached[it.nonce] }?.takeIf { it.isNotEmpty() }?.let { AttachedFiles(it) }
        Surface(
            shape = RoundedCornerShape(24.dp),
            color = MaterialTheme.colorScheme.surfaceContainerHigh,
            modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp),
        ) {
            // chat page F (owner, 14 Dec 2026, as on the PC): the field on top; under it +, the two switches and the microphone or Send
            Column(Modifier.padding(start = 4.dp, end = 6.dp, bottom = 4.dp)) {
                // text put into the field from outside (shared text, dictation, a question that came back): the cursor is
                // at its end, not before it (tablet test, 22 Dec 2026); the user's own typing keeps its cursor
                var field by remember { mutableStateOf(TextFieldValue(value, TextRange(value.length))) }
                val shown = fieldFor(value, field).also { if (it !== field) field = it }
                TextField(
                    value = shown,
                    onValueChange = { field = it; if (it.text != value) onChange(it.text) },
                    placeholder = {
                        Text(stringResource(if (recording) R.string.recording else R.string.message_hint), style = MaterialTheme.typography.bodyLarge,
                            maxLines = 1, overflow = TextOverflow.Ellipsis, color = if (recording) MaterialTheme.colorScheme.error else Color.Unspecified)
                    },
                    // a question in another script reads in its own direction: "... bills?" keeps its "?" at the end in Persian
                    textStyle = MaterialTheme.typography.bodyLarge.copy(textDirection = TextDirection.Content),
                    maxLines = maxLines,
                    modifier = Modifier.fillMaxWidth().let { m -> if (focus != null) m.focusRequester(focus) else m },
                    colors = TextFieldDefaults.colors(
                        focusedContainerColor = Color.Transparent, unfocusedContainerColor = Color.Transparent,
                        focusedIndicatorColor = Color.Transparent, unfocusedIndicatorColor = Color.Transparent,
                    ),
                )
                Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = { sheet = true }) {
                    Icon(Icons.Filled.Add, stringResource(R.string.attach))
                }
                BoxSwitches(state, vm, Modifier.weight(1f))
                // Stop turns into the microphone in the same place: a tap just after the answer ended must not start it
                val answerEnded = remember { longArrayOf(0L) }
                var wasAnswering by remember { mutableStateOf(state.answering) }
                if (wasAnswering != state.answering) { if (!state.answering) answerEnded[0] = SystemClock.uptimeMillis(); wasAnswering = state.answering }
                if (value.isBlank() && !state.answering) {
                    // hold to talk: the recording goes to the PC's speech model when the button is let go
                    Box(
                        // 48 dp to touch (Android's minimum touch target); the circle drawn inside is 40 dp
                        Modifier.size(48.dp)
                            // TalkBack: one button "Hold to talk" (double-tap and hold), not an unlabelled area
                            .semantics(mergeDescendants = true) { role = Role.Button }
                            .pointerInput(Unit) {
                                detectTapGestures(onPress = {
                                    if (SystemClock.uptimeMillis() - answerEnded[0] < 800) return@detectTapGestures
                                    if (ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                                        context.askForPermission(Manifest.permission.RECORD_AUDIO, { micPermission.launch(Manifest.permission.RECORD_AUDIO) }, { micDenied = true })
                                        return@detectTapGestures
                                    }
                                    if (!dictation.start()) {
                                        vm.say(R.string.dictation_unavailable)
                                        return@detectTapGestures
                                    }
                                    recording = true
                                    haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                                    val audio = try {
                                        tryAwaitRelease()
                                        dictation.stop()
                                    } finally {
                                        // also when the gesture is cut off (the screen changed): no recorder is left running
                                        recording = false
                                        dictation.cancel()
                                    }
                                    if (audio == null) {
                                        Toast.makeText(context, holdHint, Toast.LENGTH_SHORT).show()
                                    } else {
                                        vm.transcribe(audio, "dictation.ogg", "audio/ogg")
                                    }
                                })
                            },
                        contentAlignment = Alignment.Center,
                    ) {
                        Box(
                            Modifier.size(40.dp).clip(CircleShape)
                                .background(if (recording) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.surfaceContainer),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(StarkIcons.Mic, stringResource(R.string.hold_to_talk), Modifier.size(20.dp),
                                tint = if (recording) MaterialTheme.colorScheme.onError else MaterialTheme.colorScheme.onSurface)
                        }
                    }
                } else if (state.answering) {
                    // Material's own size: a 40 dp button with a 48 dp touch target
                    FilledIconButton(onClick = vm::stop) { Icon(StarkIcons.Stop, stringResource(R.string.stop), Modifier.size(16.dp)) }
                } else {
                    val canSend = value.isNotBlank() && target != null
                    Box(
                        Modifier.size(48.dp).clip(CircleShape)
                            .clickable(enabled = canSend, role = Role.Button) {
                                haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                onSend()
                            },
                        contentAlignment = Alignment.Center,
                    ) {
                        Box(
                            Modifier.size(40.dp).clip(CircleShape)
                                .background(if (canSend) textGradientOf(LocalStarkTheme.current) else androidx.compose.ui.graphics.SolidColor(MaterialTheme.colorScheme.surfaceContainer)),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(StarkIcons.ArrowUp, stringResource(R.string.send), Modifier.size(20.dp),
                                tint = if (canSend) onGradientOf(LocalStarkTheme.current) else MaterialTheme.colorScheme.outline)
                        }
                    }
                }
                }
            }
        }
    }
    if (sheet) AttachSheet(state, vm, target, onClose = { sheet = false })
    if (micDenied) PermissionDialog(stringResource(R.string.permission_mic)) { micDenied = false }
}

/** "Sending to the PC... 42 %" with Cancel; while a dictation is written down: that */
/** The documents attached in this chat's message box, which go with the next question: one chip each */
@Composable
internal fun AttachedFiles(names: List<String>) {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, top = 6.dp).testTag("attached-files"),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        for (name in names) {
            val said = stringResource(R.string.attached_for_next, name)
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.secondaryContainer,
                contentColor = MaterialTheme.colorScheme.onSecondaryContainer,
                modifier = Modifier.semantics(mergeDescendants = true) { contentDescription = said },
            ) {
                Row(Modifier.padding(horizontal = 10.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(StarkIcons.Document, null, Modifier.size(16.dp))
                    Text(name, Modifier.padding(start = 6.dp).widthIn(max = 220.dp), style = MaterialTheme.typography.labelMedium,
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }
    }
}

@Composable
internal fun SendingLine(state: UiState, vm: AppViewModel) {
    val part = state.uploadPart.takeIf { state.uploading }
    Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 2.dp).testTag("sending"), verticalAlignment = Alignment.CenterVertically) {
        if (part == null) CircularProgressIndicator(Modifier.size(14.dp), strokeWidth = 2.dp)
        else CircularProgressIndicator(progress = { part }, modifier = Modifier.size(14.dp), strokeWidth = 2.dp)
        val percent = part?.let { " " + Words.percent(it, LocalConfiguration.current.locales[0]) }.orEmpty()
        Text(stringResource(if (state.uploading) R.string.uploading else R.string.transcribing) + percent, style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f).padding(start = 8.dp))
        // all of it is out: the PC has the document, there is nothing left to cancel
        if (state.uploading && part != 1f) TextButton(onClick = vm::cancelUpload) { Text(stringResource(R.string.cancel)) }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun AttachSheet(state: UiState, vm: AppViewModel, target: Workspace?, onClose: () -> Unit) {
    val context = LocalContext.current
    val takePhoto = LocalTakePhoto.current
    var models by remember { mutableStateOf(false) }
    val send: (Uri, String?, String) -> Unit = { uri, mime, fallback ->
        if (target != null) vm.upload(target, nameOf(context, uri) ?: fallback, UriBody(context, uri, mime), chat = (state.screen as? Screen.Chat)?.nonce)
        onClose()
    }
    val photoFallback = stringResource(R.string.photo_file_prefix) + ".jpg"
    val documentFallback = stringResource(R.string.document_fallback)
    val pickPhoto = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> if (uri != null) send(uri, null, photoFallback) }
    val pickFile = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> if (uri != null) send(uri, null, documentFallback) }

    ModalBottomSheet(onDismissRequest = onClose, containerColor = MaterialTheme.colorScheme.surfaceContainer) {
        AttachChoices(state, target,
            camera = {
                // the sheet closes; the photo is received at the top of the app (rememberPhotoCamera)
                if (target != null) {
                    onClose()
                    takePhoto(target, (state.screen as? Screen.Chat)?.nonce)
                }
            },
            photos = { pickPhoto.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
            files = {
                pickFile.launch(arrayOf("application/pdf", "image/*", "text/*", "application/epub+zip",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "application/vnd.openxmlformats-officedocument.presentationml.presentation"))
            },
            model = { models = true })
    }
    if (models) {
        AlertDialog(
            onDismissRequest = { models = false },
            title = { Text(stringResource(R.string.model), style = MaterialTheme.typography.titleLarge) },
            text = {
                LazyColumn {
                    item {
                        ModelRow(stringResource(R.string.model_default), state.model == null) { vm.setModel(null); models = false }
                    }
                    items(state.models) { m -> ModelRow(m, state.model == m) { vm.setModel(m); models = false } }
                }
            },
            confirmButton = {},
            dismissButton = { TextButton(onClick = { models = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

/** What the add sheet offers: take a photo, pictures, files, and the model; also drawn on its own for the store pictures */
@Composable
internal fun AttachChoices(state: UiState, target: Workspace?, camera: () -> Unit, photos: () -> Unit, files: () -> Unit, model: () -> Unit) {
    Column(Modifier.verticalScroll(rememberScrollState()).navigationBarsPadding().padding(horizontal = 16.dp).padding(bottom = 16.dp)) {
        Text(stringResource(R.string.attach_title), style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(start = 4.dp, bottom = 12.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            val enabled = state.canSend && target != null
            SheetTile(StarkIcons.Camera, stringResource(R.string.attach_camera), enabled, Modifier.weight(1f), camera)
            SheetTile(StarkIcons.Image, stringResource(R.string.attach_photos), enabled, Modifier.weight(1f), photos)
            SheetTile(StarkIcons.UploadFile, stringResource(R.string.attach_files), enabled, Modifier.weight(1f), files)
        }
        Text(
            if (!state.canSend) problemTextNotAllowed() else stringResource(R.string.attach_hint, workspaceName(target?.name.orEmpty())),
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(start = 4.dp, top = 10.dp, bottom = 8.dp),
        )
        SheetRow(StarkIcons.Chip, stringResource(R.string.model), state.model ?: stringResource(R.string.model_default), model)
    }
}

@Composable
internal fun problemTextNotAllowed() = problemText(com.starkllm.app.data.Problem.NOT_ALLOWED)

@Composable
internal fun ModelRow(name: String, selected: Boolean, onClick: () -> Unit) {
    Surface(onClick = onClick, color = Color.Transparent, modifier = Modifier.fillMaxWidth()) {
        Row(Modifier.padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(24.dp), contentAlignment = Alignment.Center) { if (selected) Icon(Icons.Filled.Check, null, Modifier.size(18.dp)) }
            Text(name, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(start = 8.dp))
        }
    }
}

@Composable
internal fun SheetTile(icon: ImageVector, label: String, enabled: Boolean, modifier: Modifier, onClick: () -> Unit) {
    Surface(onClick = onClick, enabled = enabled, shape = CardShape, color = MaterialTheme.colorScheme.surfaceContainerHigh, modifier = modifier) {
        Column(Modifier.padding(vertical = 16.dp).fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
            Box(Modifier.size(40.dp).clip(CircleShape).background(MaterialTheme.colorScheme.surfaceContainer), contentAlignment = Alignment.Center) {
                Icon(icon, null, Modifier.size(20.dp), tint = if (enabled) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.outline)
            }
            Text(label, style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(top = 8.dp),
                color = if (enabled) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.outline)
        }
    }
}

@Composable
internal fun SheetRow(icon: ImageVector, title: String, value: String, onClick: () -> Unit) {
    Surface(onClick = onClick, shape = CardShape, color = MaterialTheme.colorScheme.surfaceContainerHigh, modifier = Modifier.fillMaxWidth()) {
        Row(Modifier.padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(icon, null, Modifier.size(20.dp), tint = MaterialTheme.colorScheme.primary)
            Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                Text(title, style = MaterialTheme.typography.bodyLarge)
                Text(value, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

// ---- the two switches beside + (chat page F, as on the PC): Knowledge base and Web search

/**
 * Under this width (phones) the switches show their short names, "Docs" and "Web": the full names do not fit beside +
 * and Send in Arabic or Persian. The full name stays for TalkBack; tablets show it.
 */
internal const val SHORT_SWITCHES_DP = 600

@Composable
private fun BoxSwitches(state: UiState, vm: AppViewModel, modifier: Modifier) {
    val narrow = LocalConfiguration.current.screenWidthDp < SHORT_SWITCHES_DP
    // no scrolling: the text of a switch keeps a bounded width and ends with "…" only if even the short name does not fit
    Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        BoxSwitch(state.useKnowledgeBase, stringResource(R.string.use_kb), stringResource(R.string.switch_kb_short), narrow, "kb-switch", vm::setKnowledgeBase)
        // only for a PC that says it searches the web for a phone, and not while that PC is offline (offersWebSearch);
        // only when it answered its last hello (#645): while it cannot be reached the switch is dimmed and cannot be changed
        if (state.offersWebSearch) {
            BoxSwitch(state.useWebSearch, stringResource(R.string.web_search), stringResource(R.string.switch_web_short), narrow, "web-switch",
                vm::setWebSearch, enabled = state.online)
        }
    }
}

/** A small on/off switch with its name: a track with a knob that moves to the end side when on (RTL: to the left) */
@Composable
private fun BoxSwitch(on: Boolean, name: String, short: String, narrow: Boolean, tag: String, onChange: (Boolean) -> Unit, enabled: Boolean = true) {
    val c = MaterialTheme.colorScheme
    Row(
        Modifier.heightIn(min = 48.dp).clip(RoundedCornerShape(12.dp))
            .toggleable(value = on, enabled = enabled, role = Role.Switch, onValueChange = onChange)
            .alpha(if (enabled) 1f else 0.38f)
            .padding(horizontal = 6.dp).testTag(tag),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            Modifier.size(width = 30.dp, height = 18.dp).clip(CircleShape)
                .background(if (on) c.primary else Color.Transparent)
                .border(1.5.dp, if (on) c.primary else c.onSurfaceVariant, CircleShape)
                .padding(3.dp),
            contentAlignment = if (on) Alignment.CenterEnd else Alignment.CenterStart,
        ) {
            Box(Modifier.size(12.dp).clip(CircleShape).background(if (on) c.onPrimary else c.onSurfaceVariant))
        }
        Text(if (narrow) short else name, style = MaterialTheme.typography.labelMedium, maxLines = 1,
            modifier = Modifier.padding(start = 6.dp).let { m -> if (narrow) m.semantics { contentDescription = name } else m })
    }
}

/** The field for [value]: as it is while the user types; with the cursor at the end when the text was put in from outside */
internal fun fieldFor(value: String, field: TextFieldValue): TextFieldValue =
    if (field.text == value) field else TextFieldValue(value, TextRange(value.length))

/** a text for the question field, before what is in it already */
internal fun withDraft(draft: String, typed: String): String = if (typed.isBlank() || typed == draft) draft else "$draft\n$typed"

/** Does this chat's field get the draft? The chat it is meant for; one meant for no chat goes to the new chat that is open */
internal fun takesDraft(screen: Screen.Chat, open: Boolean, draftFor: Long?): Boolean =
    draftFor == screen.nonce || draftFor == null && screen.chatId == null && open
