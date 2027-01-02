package com.starkllm.app

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.SystemClock
import android.view.WindowManager
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.IntentCompat
import androidx.fragment.app.FragmentActivity
import com.starkllm.app.data.SharedFiles
import com.starkllm.app.ui.CappedWidth
import com.starkllm.app.ui.LanguageDirection
import com.starkllm.app.ui.LockScreen
import com.starkllm.app.ui.Photos
import com.starkllm.app.ui.StarkApp
import com.starkllm.app.ui.StarkTheme
import kotlinx.coroutines.launch

/** A file or a passage of text shared to StarkLLM from another app, waiting for the user to choose what happens with it */
data class Shared(val uri: Uri?, val mime: String?, val text: String? = null)

class MainActivity : FragmentActivity() {
    private val vm: AppViewModel by viewModels()
    private var locked by mutableStateOf(false)
    private var shared by mutableStateOf<Shared?>(null)
    private var focusAsk by mutableStateOf(0)
    private var stoppedAt = 0L

    // the app's own language below Android 13 (Settings, Language); from 13 on Android applies it
    override fun attachBaseContext(newBase: android.content.Context) {
        super.attachBaseContext(com.starkllm.app.ui.AppLanguage.wrap(newBase))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        // the direction of the app's language, also right after it was changed in Settings (AppLanguage.rtl)
        com.starkllm.app.ui.AppLanguage.direct(this)
        locked = vm.state.value.appLock
        secure(vm.state.value.appLock)
        // Android ended the app in the background: the screen that was open, and with it what was typed in a chat
        vm.restoreScreen(savedInstanceState?.getString(STATE_SCREEN))
        if (savedInstanceState == null) {
            // a fresh start: photos left from an earlier run (after a restore, one may still be on its way)
            Photos.clear(this)
            handle(intent)
            // reminders switched on in an older version: their work no longer waits for a network (PC off, not at home)
            if (vm.state.value.reminders) com.starkllm.app.reminders.Reminders.keep(this)
        }
        // only while the app is in the foreground; ended in the background (no battery use there)
        lifecycleScope.launch { repeatOnLifecycle(Lifecycle.State.STARTED) { launch { vm.watchConnection() }; launch { vm.watchDay() } } }
        setContent {
            val ui by vm.state.collectAsStateWithLifecycle()
            LaunchedEffect(ui.appLock) { secure(ui.appLock) }
            StarkTheme(themeId = ui.theme) {
              LanguageDirection {
                if (locked) {
                    CappedWidth { LockScreen(this) { locked = false } }
                } else {
                    StarkApp(
                        vm,
                        activity = this,
                        shared = shared,
                        onSharedDone = { shared = null },
                        focusAsk = focusAsk,
                        // back on the start screen: into the background, as Android does for apps; an answer that is
                        // still coming in goes on (closing the app would cut it off)
                        onExit = { moveTaskToBack(true) },
                    )
                }
              }
            }
        }
    }

    /**
     * With the app lock on, the app's content is not shown in the list of recent apps and cannot be captured in a
     * screenshot or a screen recording (FLAG_SECURE): the lock would be pointless if the last screen showed there.
     */
    private fun secure(on: Boolean) {
        if (on) window.addFlags(WindowManager.LayoutParams.FLAG_SECURE) else window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handle(intent)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        vm.state.value.let { outState.putString(STATE_SCREEN, ScreenRestore.save(it.screen, it.link?.id)) }
    }

    override fun onStop() {
        super.onStop()
        stoppedAt = SystemClock.elapsedRealtime()
        vm.foreground.value = false
    }

    // App lock: after half a minute in the background the app asks for the fingerprint again
    override fun onStart() {
        super.onStart()
        vm.foreground.value = true
        if (vm.state.value.appLock && stoppedAt > 0 && SystemClock.elapsedRealtime() - stoppedAt > 30_000) locked = true
        // back from the background: whether the PC can still be reached is asked again, not taken from before (#645)
        if (stoppedAt > 0) vm.checkConnection(awayMs = SystemClock.elapsedRealtime() - stoppedAt)
    }

    private fun handle(intent: Intent?) {
        intent ?: return
        when {
            intent.action == Intent.ACTION_SEND -> {
                val uri = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)
                val text = intent.getCharSequenceExtra(Intent.EXTRA_TEXT)?.toString()?.trim()?.takeIf { it.isNotEmpty() }
                when {
                    uri != null && SharedFiles.acceptable(uri.scheme, uri.authority, Photos.authority(this)) -> shared = Shared(uri, intent.type)
                    uri != null -> vm.refuseShared()             // a file:// path, or the app's own files
                    // shared text (a passage of a web page, a message): to ask about it, or as a document for the PC
                    text != null -> shared = Shared(null, "text/plain", text)
                }
            }
            intent.getStringExtra(EXTRA_OPEN) == OPEN_DEADLINES -> if (vm.state.value.link != null) vm.go(Screen.Deadlines)
            // the "Ask" shortcut and tile: a new chat with the keyboard up (Today has no question field since chat page F)
            intent.getStringExtra(EXTRA_OPEN) == OPEN_ASK -> if (vm.state.value.link != null) {
                vm.startNewChat()
                focusAsk++
            }
            // Debug builds only (src/debug/AndroidManifest.xml): a starkllm://pair link opened with adb. The app asks first.
            BuildConfig.DEBUG && intent.data?.scheme == "starkllm" -> {
                if (vm.state.value.link != null) vm.addPc()
                vm.scanned(intent.data.toString())
            }
        }
    }

    companion object {
        const val EXTRA_OPEN = "open"
        const val OPEN_DEADLINES = "deadlines"
        const val OPEN_ASK = "ask"
        private const val STATE_SCREEN = "screen"
    }
}
