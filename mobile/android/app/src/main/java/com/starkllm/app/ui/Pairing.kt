package com.starkllm.app.ui

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.platform.LocalConfiguration
import androidx.lifecycle.compose.LifecycleResumeEffect
import android.Manifest
import android.content.ClipboardManager
import android.content.Context
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme

import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.Problem
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable
internal fun PairScreen(state: UiState, vm: AppViewModel) {
    val context = LocalContext.current
    var scanning by rememberCameraOpen()
    var denied by rememberSaveable { mutableStateOf(false) }
    var cameraFailed by rememberSaveable { mutableStateOf(false) }
    // Android (HarmonyOS at once) may refuse for good: then the tap shows this instead of doing nothing
    var settingsDialog by rememberSaveable { mutableStateOf(false) }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        scanning = granted
        denied = !granted
        if (!granted && context.answeredNoForGood(Manifest.permission.CAMERA)) settingsDialog = true
    }
    fun allowed() = ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
    // allowed meanwhile in the settings; or taken away there while the scanner was open (it would only be black)
    LifecycleResumeEffect(Unit) {
        if (allowed()) denied = false
        else if (scanning) {
            scanning = false
            denied = true
        }
        onPauseOrDispose { }
    }
    val startScan: () -> Unit = {
        cameraFailed = false
        if (allowed()) {
            scanning = true
        } else {
            context.askForPermission(Manifest.permission.CAMERA, { permission.launch(Manifest.permission.CAMERA) }, { denied = true; settingsDialog = true })
        }
    }
    val scanned = state.scanned
    if (settingsDialog) PermissionDialog(stringResource(R.string.camera_permission_needed)) { settingsDialog = false }
    when {
        scanning && scanned == null && allowed() -> ScanView(
            onCode = { code ->
                vm.scanned(code)
                if (vm.state.value.scanned != null) {
                    scanning = false
                }
            },
            onCancel = { scanning = false },
            onCameraError = { scanning = false; cameraFailed = true },
            notACode = state.notice?.notACode == true,
        )
        scanned != null -> ConfirmPair(state, vm, scanned.pcName, Words.addresses(scanned.addresses, LocalConfiguration.current.locales[0]))
        else -> StarkScaffold(
            topBar = {
                if (state.link != null) Bar(stringResource(R.string.add_pc), onBack = { vm.back() })
                // not paired yet: the settings can be opened already, for the language above all (tablet test, 22 Dec 2026)
                else Bar("") { IconButton(onClick = { vm.go(Screen.Settings) }, modifier = Modifier.testTag("pair-settings")) { Icon(Icons.Filled.Settings, stringResource(R.string.nav_settings)) } }
            },
            bottomBar = {
                Column(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 12.dp)) {
                    if (denied) {
                        Text(stringResource(R.string.camera_permission_needed), color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall)
                        // after two refusals Android no longer asks: the app's settings are the way back
                        TextButton(onClick = { openAppSettings(context) }, modifier = Modifier.padding(bottom = 4.dp)) {
                            Text(stringResource(R.string.open_settings))
                        }
                    }
                    if (cameraFailed) {
                        // without a camera: a picture of the code or the PC's link (OtherWays)
                        Text(stringResource(R.string.camera_unavailable), color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(bottom = 8.dp))
                    }
                    Button(onClick = startScan, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp), shape = RoundedCornerShape(14.dp)) {
                        Icon(StarkIcons.QrScan, null, Modifier.size(20.dp))
                        Text(stringResource(R.string.scan_button), Modifier.padding(start = 10.dp), style = MaterialTheme.typography.labelLarge)
                    }
                }
            },
        ) { pad ->
            Column(
                Modifier.padding(pad).consumeWindowInsets(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp),
            ) {
                Spacer(Modifier.height(8.dp))
                // design B: Lucy in the connection ring, not connected yet, beside the glowing logo
                Row(verticalAlignment = Alignment.CenterVertically) {
                    LucyRing(if (isCompactHeight()) 64.dp else 92.dp, live = false, description = stringResource(R.string.lucy))
                    GlowingMark(40.dp, Modifier.padding(start = 6.dp))
                }
                Spacer(Modifier.height(14.dp))
                Text(stringResource(R.string.pair_title), style = MaterialTheme.typography.headlineSmall.copy(fontWeight = androidx.compose.ui.text.font.FontWeight.Black),
                    modifier = Modifier.semantics { heading() })
                Text(stringResource(R.string.pair_subtitle), style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 6.dp))
                NoticeCard(state, vm)
                // the computer did not accept this code: the camera again at once, for the new code it shows
                if (state.notice?.problem in SCAN_AGAIN_AFTER) {
                    Button(
                        onClick = { vm.dismissNotice(); startScan() },
                        modifier = Modifier.fillMaxWidth().padding(top = 8.dp).heightIn(min = 48.dp).testTag("scan-again"),
                        shape = RoundedCornerShape(14.dp),
                    ) {
                        Icon(StarkIcons.QrScan, null, Modifier.size(18.dp))
                        Text(stringResource(R.string.scan_again), Modifier.padding(start = 10.dp))
                    }
                }
                Spacer(Modifier.height(18.dp))
                Surface(shape = CardShape, color = glassFill(), border = glassBorder(), modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        Step(1, stringResource(R.string.pair_step1))
                        Step(2, stringResource(R.string.pair_step2))
                        Step(3, stringResource(R.string.pair_step3))
                    }
                }
                OtherWays(vm)
                Row(Modifier.padding(top = 16.dp, bottom = 24.dp), verticalAlignment = Alignment.Top) {
                    Icon(Icons.Filled.Lock, null, Modifier.padding(top = 2.dp).size(14.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(stringResource(R.string.privacy_note), style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(start = 8.dp))
                }
            }
        }
    }
}

/**
 * Whether the camera is open on the pairing page. Only a tap opens it: the state is not saved, so when the page is made
 * anew (back from Settings or another app, the app restored by Android) the camera stays closed until the next tap.
 */
@Composable
internal fun rememberCameraOpen(): MutableState<Boolean> = remember { mutableStateOf(false) }

/** pairing problems after which the computer shows a new code: the pairing page offers the camera again */
internal val SCAN_AGAIN_AFTER = setOf(Problem.PAIR_REFUSED, Problem.PAIR_TIMEOUT, Problem.CODE_CLOSED, Problem.WRONG_CODE)

/** Pairing without the camera: a picture of the PC's QR code, or the link the PC copies beside it (as the iPhone app) */
@Composable
private fun OtherWays(vm: AppViewModel) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    // the system's picker: the app sees the one picture only and needs no permission
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) scope.launch { vm.scanned(withContext(Dispatchers.IO) { readPairingPicture(context, uri) }.orEmpty()) }
    }
    Column(Modifier.fillMaxWidth().padding(top = 16.dp).testTag("other-ways")) {
        OutlinedButton(
            onClick = { pick.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp), shape = RoundedCornerShape(14.dp),
        ) {
            Icon(StarkIcons.Image, null, Modifier.size(18.dp))
            Text(stringResource(R.string.choose_qr_picture), Modifier.padding(start = 10.dp), textAlign = TextAlign.Center)
        }
        Text(stringResource(R.string.paste_pairing_link), style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 14.dp, bottom = 6.dp))
        // the clipboard is read on this tap only; the text goes the way of a scanned code (parse, confirm, pair)
        OutlinedButton(
            onClick = { vm.scanned(clipboardText(context)) },
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp), shape = RoundedCornerShape(14.dp),
        ) { Text(stringResource(R.string.paste_link), textAlign = TextAlign.Center) }
    }
}

private fun clipboardText(context: Context): String =
    context.getSystemService(ClipboardManager::class.java)?.primaryClip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.text?.toString().orEmpty()

@Composable
private fun Step(n: Int, text: String) {
    Row(verticalAlignment = Alignment.Top) {
        Box(
            Modifier.size(28.dp).clip(CircleShape).background(textGradientOf(LocalStarkTheme.current)),
            contentAlignment = Alignment.Center,
        ) { Text(Words.number("$n", LocalConfiguration.current.locales[0]), style = MaterialTheme.typography.labelMedium, color = onGradientOf(LocalStarkTheme.current)) }
        Text(text, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 12.dp, top = 2.dp))
    }
}

@Composable
private fun ScanView(onCode: (String) -> Unit, onCancel: () -> Unit, onCameraError: () -> Unit, notACode: Boolean) {
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        QrScanner(onCode = onCode, onError = onCameraError, modifier = Modifier.fillMaxSize())
        Box(Modifier.align(Alignment.Center).size(if (isCompactHeight()) 160.dp else 240.dp).border(BorderStroke(2.dp, Color.White.copy(alpha = 0.9f)), RoundedCornerShape(24.dp)))
        IconButton(
            onClick = onCancel,
            modifier = Modifier.statusBarsPadding().padding(8.dp),
            colors = IconButtonDefaults.iconButtonColors(containerColor = Color.Black.copy(alpha = 0.45f), contentColor = Color.White),
        ) { Icon(Icons.Filled.Close, stringResource(R.string.cancel)) }
        ScanHint(notACode, Modifier.align(Alignment.BottomCenter))
    }
}

/** how long the camera looks before the hint says what helps (a very bright screen, or the link instead) */
internal const val SCAN_HELP_AFTER_MS = 10_000L

/** The line under the camera picture; after [SCAN_HELP_AFTER_MS] without a code it says what helps */
@Composable
internal fun ScanHint(notACode: Boolean, modifier: Modifier = Modifier) {
    var slow by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        delay(SCAN_HELP_AFTER_MS)
        slow = true
    }
    Surface(
        color = Color.Black.copy(alpha = 0.6f),
        contentColor = Color.White,
        shape = RoundedCornerShape(12.dp),
        modifier = modifier.navigationBarsPadding().padding(24.dp),
    ) {
        Text(
            stringResource(
                when {
                    notACode -> R.string.not_a_starkllm_code
                    slow -> R.string.scan_help
                    else -> R.string.scan_hint
                },
            ),
            style = MaterialTheme.typography.bodyMedium,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
        )
    }
}

@Composable
private fun ConfirmPair(state: UiState, vm: AppViewModel, pcName: String, addresses: String) {
    StarkScaffold(
        bottomBar = {
            Column(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (state.busy) {
                    LinearProgressIndicator(Modifier.fillMaxWidth())
                    Text(stringResource(R.string.pairing_progress), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    // the computer may wait up to 2 minutes for "Allow": the phone can stop it; nothing is stored then
                    TextButton(onClick = vm::cancelPairing, modifier = Modifier.fillMaxWidth().testTag("pair-cancel")) { Text(stringResource(R.string.cancel)) }
                } else {
                    Button(onClick = vm::confirmPairing, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp), shape = RoundedCornerShape(14.dp)) {
                        Text(stringResource(R.string.pair_button), style = MaterialTheme.typography.labelLarge)
                    }
                    TextButton(onClick = vm::cancelPairing, modifier = Modifier.fillMaxWidth()) { Text(stringResource(R.string.cancel)) }
                }
            }
        },
    ) { pad ->
        Column(Modifier.padding(pad).consumeWindowInsets(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp)) {
            Spacer(Modifier.height(20.dp))
            GlowingMark(56.dp)
            Spacer(Modifier.height(10.dp))
            val match = state.pairMatch.takeIf { state.busy }
            Text(if (match != null) stringResource(R.string.pair_allow_title) else stringResource(R.string.confirm_pair_title, bidi(pcName)),
                style = MaterialTheme.typography.headlineSmall)
            if (match != null) PairMatchCode(match)
            else Text(stringResource(R.string.confirm_pair_body, addresses), style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 8.dp))
            NoticeCard(state, vm, Modifier.padding(top = 12.dp))
        }
    }
}

/** The six digits the computer shows too (as "123 456", left to right in every language) and what to do there */
@Composable
private fun PairMatchCode(match: String) {
    Text(stringResource(R.string.pair_allow_body), style = MaterialTheme.typography.bodyMedium,
        color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 8.dp))
    Text(match.chunked(3).joinToString(" "), style = MaterialTheme.typography.displaySmall.copy(textDirection = TextDirection.Ltr, fontWeight = FontWeight.Bold),
        modifier = Modifier.padding(top = 16.dp).testTag("pair-match").semantics { contentDescription = match.toList().joinToString(" ") })
}

/** App lock (Settings): the app's content stays hidden until the phone confirmed the person */
@Composable
fun LockScreen(activity: FragmentActivity, onUnlocked: () -> Unit) {
    val title = stringResource(R.string.lock_title)
    val unlock = { confirmPerson(activity, title, null, onUnlocked) }
    LaunchedEffect(Unit) { unlock() }
    // scrolls when large text does not fit (or the phone is held sideways), else in the middle
    BoxWithConstraints(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
    Column(
        Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).heightIn(min = maxHeight).padding(32.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        GlowingMark(64.dp)
        Text(title, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onBackground,
            modifier = Modifier.padding(top = 20.dp, bottom = 20.dp))
        Button(onClick = unlock, shape = RoundedCornerShape(14.dp)) {
            Icon(Icons.Filled.Lock, null, Modifier.size(18.dp))
            Text(stringResource(R.string.unlock), Modifier.padding(start = 8.dp))
        }
    }
    }
}
