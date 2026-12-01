package com.starkllm.app.look

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.Image
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.view.WindowManager
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.starkllm.app.MainActivity
import com.starkllm.app.R
import com.starkllm.app.data.ApiException
import com.starkllm.app.data.Helper
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.ByteArrayOutputStream

/**
 * "Look with me" (docs/phone-helper.md, stage 2; experimental): one session of single screen pictures.
 *
 *  * It starts only with the result of Android's own consent dialog, asked each time (a token is used once).
 *  * While it runs there is a notification with "Next step" and "Stop"; Android shows its own sign of screen sharing.
 *  * A picture is taken only [LookSession.DELAY_MS] after the user tapped "Next step" (here or in the app), one per
 *    tap. Between the taps nothing is drawn for this app: the virtual display has no surface. No video.
 *  * A black or protected picture is not sent. A picture goes, scaled down, to the paired PC on the home network and
 *    nowhere else; it is never written to a file. The app shows it back with a marker; the user taps himself.
 *  * The session ends by itself after three minutes, when the screen is locked, when Android ends the sharing, and on
 *    "Stop". Then the picture, the words and a request on its way are dropped.
 *
 * No overlay over other apps, no accessibility service, no taps for the user.
 */
class LookService : Service() {
    private val handler = Handler(Looper.getMainLooper())
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val session = LookSession()
    private var projection: MediaProjection? = null
    private var display: VirtualDisplay? = null
    private var reader: ImageReader? = null
    private var sending: Job? = null
    private var listening = false
    private var closing = false

    private val locked = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = end(LookSession.End.LOCKED)
    }
    private val sharingEnded = object : MediaProjection.Callback() {
        override fun onStop() = end(LookSession.End.SYSTEM)
    }
    private val timeUp = Runnable { end(LookSession.End.TIME) }
    private val take = Runnable { capture() }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> start(intent)
            ACTION_NEXT -> next()
            ACTION_STOP -> end(LookSession.End.STOPPED)
            else -> if (!session.active()) stopSelf()
        }
        return START_NOT_STICKY
    }

    private fun start(intent: Intent) {
        if (session.active()) return
        getSystemService(NotificationManager::class.java)
            .createNotificationChannel(NotificationChannel(CHANNEL, getString(R.string.channel_look), NotificationManager.IMPORTANCE_LOW))
        // the service must be in the foreground, as screen sharing, before the token may be used (Android 14)
        val inFront = runCatching { startForeground(ID, notification(getString(R.string.look_notification)), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION) }.isSuccess
        @Suppress("DEPRECATION")
        val consent: Intent? = if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(EXTRA_DATA, Intent::class.java) else intent.getParcelableExtra(EXTRA_DATA)
        val p = if (inFront && consent != null) runCatching {
            getSystemService(MediaProjectionManager::class.java).getMediaProjection(intent.getIntExtra(EXTRA_CODE, 0), consent)
        }.getOrNull() else null
        if (p == null) {
            Look.state.value = LookUi(ended = LookSession.End.SYSTEM)
            stopForeground(STOP_FOREGROUND_REMOVE)
            stopSelf()
            return
        }
        try {
            p.registerCallback(sharingEnded, handler)
            val (w, h) = screenSize().let { ScreenPicture.scaled(it.first, it.second) }
            val r = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 2)
            // one virtual display per consent; without a surface nothing is drawn for us until the user asks for a picture
            display = p.createVirtualDisplay("StarkLLM Look", w, h, resources.displayMetrics.densityDpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, null, null, handler)
            reader = r
            projection = p
        } catch (e: Exception) {
            projection = p
            session.start()
            end(LookSession.End.SYSTEM)
            return
        }
        // Android 15 ends the sharing at the lock screen by itself; older versions do not, so the app does
        ContextCompat.registerReceiver(this, locked, IntentFilter(Intent.ACTION_SCREEN_OFF), ContextCompat.RECEIVER_NOT_EXPORTED)
        listening = true
        session.start()
        handler.postDelayed(timeUp, session.limitMs)
        Look.state.value = LookUi(active = true, endsAt = System.currentTimeMillis() + session.limitMs)
    }

    private fun screenSize(): Pair<Int, Int> =
        if (Build.VERSION.SDK_INT >= 30) getSystemService(WindowManager::class.java).maximumWindowMetrics.bounds.let { it.width() to it.height() }
        else resources.displayMetrics.let { it.widthPixels to it.heightPixels }

    /** the user tapped "Next step": the picture is taken a few seconds later, so that the screen in question is in front */
    private fun next() {
        if (!session.tapNext()) return
        Look.state.update { it.copy(phase = LookSession.Phase.WAITING, pictureAt = System.currentTimeMillis() + LookSession.DELAY_MS, picture = null, step = null, note = null) }
        notify(getString(R.string.look_notification_soon))
        handler.postDelayed(take, LookSession.DELAY_MS)
    }

    private fun capture() {
        val r = reader
        val d = display
        if (r == null || d == null || !session.capture()) return
        Look.state.update { it.copy(phase = LookSession.Phase.WORKING) }
        // a frame left from the picture before is not this picture
        runCatching { r.acquireLatestImage()?.close() }
        var got = false
        val giveUp = Runnable {
            if (!got) {
                got = true
                runCatching { d.surface = null }
                r.setOnImageAvailableListener(null, null)
                finish(note = LookUi.Note.NO_PICTURE)
            }
        }
        r.setOnImageAvailableListener({ source ->
            val image = runCatching { source.acquireLatestImage() }.getOrNull() ?: return@setOnImageAvailableListener
            if (got) {
                image.close()
                return@setOnImageAvailableListener
            }
            got = true
            handler.removeCallbacks(giveUp)
            // one picture: the surface goes at once, nothing more is drawn for us
            runCatching { d.surface = null }
            source.setOnImageAvailableListener(null, null)
            val jpeg = try {
                runCatching { toJpeg(image) }.getOrNull()
            } finally {
                image.close()
            }
            if (jpeg == null) finish(note = LookUi.Note.BLANK) else send(jpeg)
        }, handler)
        runCatching { d.surface = r.surface }
        handler.postDelayed(giveUp, 2500)
    }

    /** the picture as a JPEG in memory, or null when it is black or protected (then it is not sent) */
    private fun toJpeg(image: Image): ByteArray? {
        val plane = image.planes[0]
        val rowPixels = plane.rowStride / plane.pixelStride
        val full = Bitmap.createBitmap(rowPixels, image.height, Bitmap.Config.ARGB_8888)
        full.copyPixelsFromBuffer(plane.buffer)
        val bitmap = if (rowPixels == image.width) full else Bitmap.createBitmap(full, 0, 0, image.width, image.height).also { full.recycle() }
        val pixels = IntArray(bitmap.width * bitmap.height)
        bitmap.getPixels(pixels, 0, bitmap.width, 0, 0, bitmap.width, bitmap.height)
        val blank = ScreenPicture.looksBlank(pixels, bitmap.width, bitmap.height)
        pixels.fill(0)
        val out = if (blank) null else ByteArrayOutputStream().also { bitmap.compress(Bitmap.CompressFormat.JPEG, 80, it) }.toByteArray()
        bitmap.recycle()
        return out
    }

    private fun send(jpeg: ByteArray) {
        val toPc = Look.send ?: return finish(note = LookUi.Note.FAILED)
        val helper = Helper.of(this)
        sending = scope.launch {
            var note: LookUi.Note? = null
            val step = try {
                LookRules.check(toPc(jpeg, Look.goal), helper)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                val detail = (e as? ApiException)?.detail.orEmpty()
                note = when {
                    "no-vision-model" in detail || "cloud-model" in detail -> LookUi.Note.NO_MODEL
                    "look-at-home" in detail || "not-available" in detail -> LookUi.Note.ONLY_HOME
                    else -> LookUi.Note.FAILED
                }
                null
            }
            if (!session.active()) return@launch
            // the picture is kept (in memory) only when there is something to show on it
            val shown = step != null && (step.kind == LookStep.Kind.STEP || step.kind == LookStep.Kind.DONE)
            finish(note = note, step = step, picture = if (shown) jpeg else null)
            if (shown) notify(getString(R.string.look_ready))
        }
    }

    private fun finish(note: LookUi.Note? = null, step: LookStep? = null, picture: ByteArray? = null) {
        session.done()
        if (!session.active()) return
        Look.state.update { it.copy(phase = LookSession.Phase.IDLE, note = note, step = step, picture = picture) }
        if (picture == null) notify(getString(R.string.look_notification))
    }

    private fun end(reason: LookSession.End) {
        if (closing) return
        closing = true
        val was = session.ended ?: reason
        session.end(reason)
        handler.removeCallbacks(timeUp)
        handler.removeCallbacks(take)
        // a picture on its way to the PC is cancelled there too (the PC drops it when the connection closes)
        sending?.cancel()
        if (listening) runCatching { unregisterReceiver(locked) }
        listening = false
        runCatching { display?.release() }
        runCatching { reader?.close() }
        runCatching { projection?.unregisterCallback(sharingEnded) }
        runCatching { projection?.stop() }
        display = null
        reader = null
        projection = null
        // the picture and the words go with the session
        Look.state.value = LookUi(ended = was)
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    override fun onDestroy() {
        if (session.active()) end(LookSession.End.SYSTEM)
        scope.cancel()
        super.onDestroy()
    }

    private fun action(name: String, code: Int): PendingIntent =
        PendingIntent.getService(this, code, Intent(this, LookService::class.java).setAction(name), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    private fun notification(text: String): Notification {
        val open = PendingIntent.getActivity(this, 5, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        return NotificationCompat.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_starkllm)
            .setContentTitle(getString(R.string.look_title))
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setContentIntent(open)
            .setOngoing(true)
            .setSilent(true)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .addAction(0, getString(R.string.look_next_short), action(ACTION_NEXT, 6))
            .addAction(0, getString(R.string.look_stop), action(ACTION_STOP, 7))
            .build()
    }

    private fun notify(text: String) {
        if (session.active()) runCatching { getSystemService(NotificationManager::class.java).notify(ID, notification(text)) }
    }

    companion object {
        private const val CHANNEL = "look"
        private const val ID = 8
        const val ACTION_START = "com.starkllm.app.look.START"
        const val ACTION_NEXT = "com.starkllm.app.look.NEXT"
        const val ACTION_STOP = "com.starkllm.app.look.STOP"
        const val EXTRA_CODE = "code"
        const val EXTRA_DATA = "data"

        /** [code] and [consent]: the result of Android's consent dialog (MediaProjectionManager.createScreenCaptureIntent) */
        fun start(context: Context, code: Int, consent: Intent) {
            runCatching {
                context.startForegroundService(Intent(context, LookService::class.java).setAction(ACTION_START).putExtra(EXTRA_CODE, code).putExtra(EXTRA_DATA, consent))
            }
        }

        fun next(context: Context) {
            if (Look.state.value.active) runCatching { context.startService(Intent(context, LookService::class.java).setAction(ACTION_NEXT)) }
        }

        fun stop(context: Context) {
            if (Look.state.value.active) runCatching { context.startService(Intent(context, LookService::class.java).setAction(ACTION_STOP)) }
        }
    }
}
