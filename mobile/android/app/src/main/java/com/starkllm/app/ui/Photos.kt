package com.starkllm.app.ui

import com.starkllm.app.data.Problem
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import com.starkllm.app.AppViewModel
import com.starkllm.app.R
import com.starkllm.app.data.Workspace
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.asRequestBody
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * Photos of letters for the PC: taken by the camera app into the app's cache (shared with it through the FileProvider),
 * sent to the PC, and then deleted. No photo stays on the phone.
 */
object Photos {
    private fun dir(context: Context) = File(context.cacheDir, "photos")

    fun authority(context: Context) = "${context.packageName}.files"

    /** "Photo-2026-11-19-081500.jpg", with the word in the phone's language */
    fun name(context: Context): String =
        context.getString(R.string.photo_file_prefix) + "-" + SimpleDateFormat("yyyy-MM-dd-HHmmss", Locale.ROOT).format(Date()) + ".jpg"

    fun newFile(context: Context): File = File(dir(context).apply { mkdirs() }, name(context))

    fun noRoom(context: Context): Boolean = context.cacheDir.usableSpace < 16L * 1024 * 1024

    /** At a fresh start of the app: photos left over (the app was ended while one was taken or sent) */
    fun clear(context: Context) {
        dir(context).listFiles()?.forEach { it.delete() }
    }
}

/**
 * Takes a photo and sends it into the workspace. chat: the mark of the chat it was taken in (its attach sheet), so the
 * photo goes with that chat's next question (FreshUploads); null outside a chat.
 */
internal val LocalTakePhoto = compositionLocalOf<(Workspace, Long?) -> Unit> { { _, _ -> } }

/**
 * The camera for photos of letters, kept at the top of the app (StarkApp) and with saved state: the camera app is in
 * front while the photo is taken, and Android may end StarkLLM meanwhile. The attach sheet (closed by then) could not
 * receive the photo; this can, and it still knows the file and the workspace.
 */
@Composable
internal fun rememberPhotoCamera(vm: AppViewModel): (Workspace, Long?) -> Unit {
    val context = LocalContext.current
    var path by rememberSaveable { mutableStateOf<String?>(null) }
    var workspaceId by rememberSaveable { mutableIntStateOf(0) }
    var workspaceName by rememberSaveable { mutableStateOf("") }
    var chat by rememberSaveable { mutableStateOf<Long?>(null) }
    var denied by rememberSaveable { mutableStateOf(false) }
    // a photo the PC found too dark, blurred ... (PhoneUploads.problems): the user decides, "Use anyway" or "Take again"
    var asked by rememberSaveable { mutableStateOf<String?>(null) }
    var problem by rememberSaveable { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    val send = { file: File ->
        vm.upload(Workspace(workspaceId, workspaceName), file.name, file.asRequestBody("image/jpeg".toMediaType()), chat = chat, onDone = { file.delete() })
    }
    val take = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        val file = path?.let(::File)
        path = null
        if (file != null) {
            if (ok && file.length() > 0) {
                scope.launch {
                    var found: String? = null
                    try {
                        found = vm.uploads.problems(file).firstOrNull { photoProblemText(it) != null }
                    } finally {
                        // also when the app was closed meanwhile: the photo is sent, never lost
                        if (found == null || !isActive) send(file) else { asked = file.absolutePath; problem = found }
                    }
                }
            } else {
                file.delete()
            }
        }
    }
    val start = rememberUpdatedState<() -> Unit> start@{
        // without room for the picture the camera app would come back with nothing, and nothing would be said
        if (Photos.noRoom(context)) {
            vm.show(Problem.NO_SPACE)
            return@start
        }
        val file = Photos.newFile(context)
        path = file.absolutePath
        try {
            take.launch(FileProvider.getUriForFile(context, Photos.authority(context), file))
        } catch (e: Exception) {
            file.delete()       // no camera app on the phone, or the device does not let it be used
            path = null
            vm.say(R.string.camera_unavailable)
        }
    }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) start.value() else {
            denied = true
        }
    }
    if (denied) PermissionDialog(stringResource(R.string.camera_permission_needed)) { denied = false }
    val askedFile = asked?.let(::File)
    val text = problem?.let { photoProblemText(it) }
    if (askedFile != null && text != null) {
        if (askedFile.exists()) {
            val use = { asked = null; problem = null; send(askedFile) }
            PhotoCoachDialog(stringResource(text), use = use, again = {
                asked = null
                problem = null
                askedFile.delete()
                start.value()
            })
        } else {
            LaunchedEffect(askedFile) {     // the app was ended meanwhile, and its photos cleared (Photos.clear)
                asked = null
                problem = null
            }
        }
    }
    return remember<(Workspace, Long?) -> Unit> {
        { ws, inChat ->
            workspaceId = ws.id
            workspaceName = ws.name
            chat = inChat
            if (ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) start.value()
            // refused for good (HarmonyOS: after one refusal): the dialog with the settings, not a prompt that never comes
            else context.askForPermission(Manifest.permission.CAMERA, { permission.launch(Manifest.permission.CAMERA) }, { denied = true })
        }
    }
}

/** What the PC said about a photo (backend services/photo_quality.py), in simple words; null for a word not known here */
internal fun photoProblemText(problem: String): Int? = when (problem) {
    "dark" -> R.string.photo_dark
    "bright" -> R.string.photo_bright
    "blurry" -> R.string.photo_blurry
    "cut" -> R.string.photo_cut
    "shadow" -> R.string.photo_shadow
    "small" -> R.string.photo_small
    "tilted" -> R.string.photo_tilted
    else -> null
}

/** "Check the photo": never in the way. Going back also keeps the photo (it is sent). */
@Composable
internal fun PhotoCoachDialog(text: String, use: () -> Unit, again: () -> Unit) {
    AlertDialog(
        onDismissRequest = use,
        title = { Text(stringResource(R.string.photo_check_title), style = MaterialTheme.typography.titleLarge) },
        text = { Text(text, style = MaterialTheme.typography.bodyMedium) },
        confirmButton = { TextButton(onClick = again, modifier = Modifier.testTag("photo-again")) { Text(stringResource(R.string.photo_take_again)) } },
        dismissButton = { TextButton(onClick = use, modifier = Modifier.testTag("photo-use")) { Text(stringResource(R.string.photo_use_anyway)) } },
    )
}
