package com.starkllm.app.ui

import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import androidx.core.app.ActivityCompat
import com.starkllm.app.data.AppPrefs
import android.net.Uri
import android.provider.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import com.starkllm.app.R

/** The app's page in Android's settings, where a refused permission can be allowed */
fun openAppSettings(context: Context) {
    runCatching {
        context.startActivity(
            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        )
    }
}

/**
 * Android's prompt will not come again: the app asked before, the permission is not granted, and Android has nothing
 * left to explain (shouldShowRequestPermissionRationale is false after "don't ask again", and on HarmonyOS after any
 * refusal). A tap then only needs to say so and lead to the app's settings; launching the request would do nothing.
 */
fun refusedForGood(granted: Boolean, askedBefore: Boolean, canExplain: Boolean): Boolean = !granted && askedBefore && !canExplain

/** The activity behind a composable's context (it may be wrapped) */
private fun Context.activityOrNull(): Activity? = generateSequence(this) { (it as? ContextWrapper)?.baseContext }.filterIsInstance<Activity>().firstOrNull()

/** [refusedForGood] for [permission] now */
internal fun Context.permissionRefusedForGood(permission: String): Boolean {
    val granted = androidx.core.content.ContextCompat.checkSelfPermission(this, permission) == android.content.pm.PackageManager.PERMISSION_GRANTED
    val canExplain = activityOrNull()?.let { ActivityCompat.shouldShowRequestPermissionRationale(it, permission) } ?: false
    return refusedForGood(granted, AppPrefs(this).askedFor(permission), canExplain)
}

/**
 * The tap of a button that needs [permission]: asks Android ([launch]), unless Android will not ask again, then
 * [refusedForGood] (a dialog with the settings). The app remembers that it asked, which is how a first request is told
 * from a refusal for good.
 */
internal fun Context.askForPermission(permission: String, launch: () -> Unit, refusedForGood: () -> Unit) {
    if (permissionRefusedForGood(permission)) {
        refusedForGood()
    } else {
        AppPrefs(this).markAsked(permission)
        launch()
    }
}

/** Android has just answered "no" and will not ask again (no rationale): the settings are the only way */
internal fun Context.answeredNoForGood(permission: String): Boolean =
    activityOrNull()?.let { !ActivityCompat.shouldShowRequestPermissionRationale(it, permission) } ?: false

/**
 * A permission was refused (or Android no longer asks, after "Don't allow" twice): what it is needed for, and the way
 * to the app's settings. Before, a refusal did nothing at all and the button seemed broken.
 */
@Composable
internal fun PermissionDialog(text: String, onDismiss: () -> Unit) {
    val context = LocalContext.current
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(R.string.permission_title), style = MaterialTheme.typography.titleLarge) },
        text = { Text(text, style = MaterialTheme.typography.bodyMedium) },
        confirmButton = {
            TextButton(onClick = { openAppSettings(context); onDismiss() }) { Text(stringResource(R.string.open_settings)) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.close)) } },
    )
}
