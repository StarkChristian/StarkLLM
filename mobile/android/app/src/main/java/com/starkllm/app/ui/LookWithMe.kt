package com.starkllm.app.ui

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.graphics.BitmapFactory
import android.media.projection.MediaProjectionManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.UiState
import com.starkllm.app.data.Route
import com.starkllm.app.data.route
import com.starkllm.app.look.Look
import com.starkllm.app.look.LookBox
import com.starkllm.app.look.LookSession
import com.starkllm.app.look.LookStep
import com.starkllm.app.look.LookUi
import kotlinx.coroutines.delay

/**
 * "Look with me" (docs/phone-helper.md, stage 2; experimental, off by default): the card under "Help with this phone".
 * It says what happens before it starts, asks Android's consent each time, and shows each picture back with a marker
 * and one sentence. Everything happens inside StarkLLM: nothing is drawn over other apps and nothing is tapped for the user.
 */
@Composable
internal fun LookCard(state: UiState, vm: AppViewModel, goal: String) {
    val context = LocalContext.current
    val locale = LocalConfiguration.current.locales[0]
    val look by Look.state.collectAsState()
    // only at home: the PC said that it looks (its own switch) and the last answer came over the home network
    val atHome = state.hello?.look == true && state.hello.route == Route.HOME
    val consent = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val data = result.data
        if (result.resultCode == Activity.RESULT_OK && data != null) vm.lookStart(result.resultCode, data, goal)
    }
    val askConsent = {
        // Android's own dialog, every time; the user may choose one app instead of the whole screen there (Android 14)
        consent.launch(context.getSystemService(MediaProjectionManager::class.java).createScreenCaptureIntent())
    }
    // the notification has "Next step" and "Stop": asked for first, and the session starts either way
    val notifications = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { askConsent() }
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(look.active) {
        while (look.active) {
            now = System.currentTimeMillis()
            delay(500)
        }
    }
    Surface(shape = CardShape, color = MaterialTheme.colorScheme.surfaceContainer, modifier = Modifier.fillMaxWidth().testTag("look-card")) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(stringResource(R.string.look_title), style = MaterialTheme.typography.titleMedium)
            if (!look.active) {
                look.ended?.let { Text(endedText(it), style = MaterialTheme.typography.bodyMedium, modifier = Modifier.testTag("look-ended")) }
                Text(stringResource(R.string.look_intro), style = MaterialTheme.typography.bodyMedium)
                Text(stringResource(R.string.look_people), style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold, modifier = Modifier.testTag("look-people"))
                if (!atHome) Text(stringResource(R.string.look_only_home), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("look-only-home"))
                Button(
                    onClick = {
                        if (Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                            notifications.launch(Manifest.permission.POST_NOTIFICATIONS)
                        } else askConsent()
                    },
                    enabled = atHome && goal.isNotBlank(),
                    modifier = Modifier.fillMaxWidth().testTag("look-start"),
                ) { Text(stringResource(R.string.look_start)) }
            } else {
                val left = ((look.endsAt - now).coerceAtLeast(0) + 999) / 1000
                Text(
                    stringResource(R.string.look_time_left, Words.number((left / 60).toString(), locale), Words.number((left % 60 / 10).toString(), locale) + Words.number((left % 10).toString(), locale)),
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                when (look.phase) {
                    LookSession.Phase.WAITING -> Text(
                        stringResource(R.string.look_countdown, Words.number((((look.pictureAt - now).coerceAtLeast(0) + 999) / 1000).toString(), locale)),
                        style = MaterialTheme.typography.bodyLarge, modifier = Modifier.testTag("look-countdown"),
                    )
                    LookSession.Phase.WORKING -> Text(stringResource(R.string.look_waiting), style = MaterialTheme.typography.bodyLarge)
                    LookSession.Phase.IDLE -> Unit
                }
                look.note?.let { Text(noteText(it), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.testTag("look-note")) }
                look.step?.let { step ->
                    when (step.kind) {
                        LookStep.Kind.STEP, LookStep.Kind.DONE -> {
                            Text(step.text, style = MaterialTheme.typography.titleMedium, modifier = Modifier.testTag("look-text"))
                            look.picture?.let { MarkedPicture(it, step.box) }
                        }
                        LookStep.Kind.REFUSE_SENSITIVE -> Text(stringResource(R.string.look_refuse_sensitive), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.testTag("look-refused"))
                        LookStep.Kind.REFUSE_UNSURE -> Text(stringResource(R.string.look_refuse_unsure), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.testTag("look-refused"))
                    }
                }
                Button(onClick = { vm.lookNext() }, enabled = look.phase == LookSession.Phase.IDLE, modifier = Modifier.fillMaxWidth().testTag("look-next")) {
                    Text(stringResource(R.string.look_next))
                }
                OutlinedButton(onClick = { vm.lookStop() }, modifier = Modifier.fillMaxWidth().testTag("look-stop")) { Text(stringResource(R.string.look_stop)) }
            }
        }
    }
}

@Composable
private fun endedText(end: LookSession.End) = stringResource(
    when (end) {
        LookSession.End.TIME -> R.string.look_ended_time
        LookSession.End.LOCKED -> R.string.look_ended_lock
        LookSession.End.STOPPED -> R.string.look_ended_stop
        LookSession.End.SYSTEM -> R.string.look_ended_system
    },
)

@Composable
private fun noteText(note: LookUi.Note) = when (note) {
    LookUi.Note.BLANK -> stringResource(R.string.look_blank)
    LookUi.Note.NO_PICTURE -> stringResource(R.string.look_no_picture)
    LookUi.Note.NO_MODEL -> stringResource(R.string.look_no_model)
    LookUi.Note.ONLY_HOME -> stringResource(R.string.look_only_home)
    LookUi.Note.FAILED -> stringResource(R.string.look_failed)
}

/** the picture of the user's own screen, shown back inside the app with a frame around the element to tap */
@Composable
private fun MarkedPicture(jpeg: ByteArray, box: LookBox?) {
    val bitmap = remember(jpeg) { runCatching { BitmapFactory.decodeByteArray(jpeg, 0, jpeg.size) }.getOrNull() } ?: return
    // a strong red with a white edge: seen on light and on dark pictures, in every theme of the app
    val marker = Color(0xFFD32F2F)
    Image(
        bitmap.asImageBitmap(),
        contentDescription = stringResource(R.string.look_marker),
        modifier = Modifier.fillMaxWidth().aspectRatio(bitmap.width.toFloat() / bitmap.height).clip(RoundedCornerShape(10.dp)).testTag("look-picture")
            .drawWithContent {
                drawContent()
                if (box != null) {
                    val pad = 4.dp.toPx()
                    val corner = CornerRadius(8.dp.toPx())
                    val at = Offset(box.x * size.width - pad, box.y * size.height - pad)
                    val area = Size(box.w * size.width + 2 * pad, box.h * size.height + 2 * pad)
                    drawRoundRect(Color.White, at, area, corner, style = Stroke(7.dp.toPx()))
                    drawRoundRect(marker, at, area, corner, style = Stroke(4.dp.toPx()))
                }
            },
    )
}
