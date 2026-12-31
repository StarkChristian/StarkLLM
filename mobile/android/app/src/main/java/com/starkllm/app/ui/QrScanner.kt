package com.starkllm.app.ui

import java.util.concurrent.atomic.AtomicReference
import androidx.lifecycle.LiveData
import androidx.camera.core.CameraState
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import android.util.Size
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.camera.core.FocusMeteringAction
import androidx.camera.core.SurfaceOrientedMeteringPointFactory
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.LuminanceSource
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.ReaderException
import com.google.zxing.common.GlobalHistogramBinarizer
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.multi.qrcode.QRCodeMultiReader
import com.google.zxing.qrcode.QRCodeReader
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * The camera preview that reads a QR code (ZXing on the camera's brightness plane). Nothing is stored or sent: the
 * frames are only looked at, and onCode gets the text of the first QR code seen. onError: the camera cannot be used
 * (no camera, or another app has it); the back camera is preferred, a phone with only a front camera uses that one.
 */
@Composable
fun QrScanner(onCode: (String) -> Unit, onError: () -> Unit, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val latest = rememberUpdatedState(onCode)
    val latestError = rememberUpdatedState(onError)
    val found = remember { AtomicBoolean(false) }
    val watched = remember { AtomicReference<LiveData<CameraState>?>(null) }
    val cycling = remember { AtomicReference<Pair<android.view.View, Runnable>?>(null) }
    val analyzer = remember { Executors.newSingleThreadExecutor() }
    val providerFuture = remember { ProcessCameraProvider.getInstance(context) }

    AndroidView(
        modifier = modifier,
        factory = { ctx ->
            val view = PreviewView(ctx).apply { scaleType = PreviewView.ScaleType.FILL_CENTER }
            providerFuture.addListener({
                try {
                    val provider = providerFuture.get()
                    val camera = when {
                        provider.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA) -> CameraSelector.DEFAULT_BACK_CAMERA
                        provider.hasCamera(CameraSelector.DEFAULT_FRONT_CAMERA) -> CameraSelector.DEFAULT_FRONT_CAMERA
                        else -> throw IllegalStateException("no camera")
                    }
                    val preview = Preview.Builder().build().also { it.setSurfaceProvider(view.surfaceProvider) }
                    // 1280x720 frames: the default 640x480 made the dense pairing code readable only from one distance
                    val analysis = ImageAnalysis.Builder()
                        .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                        .setResolutionSelector(
                            ResolutionSelector.Builder()
                                .setResolutionStrategy(
                                    ResolutionStrategy(Size(1280, 720), ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER),
                                )
                                .build(),
                        )
                        .build()
                    val reader = QRCodeReader()
                    analysis.setAnalyzer(analyzer) { image ->
                        val text = try {
                            decode(image, reader)
                        } finally {
                            image.close()
                        }
                        if (text != null && found.compareAndSet(false, true)) {
                            ContextCompat.getMainExecutor(ctx).execute {
                                latest.value(text)
                                found.set(false)          // a wrong code: the screen keeps scanning
                            }
                        }
                    }
                    provider.unbindAll()
                    // a camera that is switched off (by the device's administrator) or held by another app does not fail here:
                    // CameraX says so afterwards, and the picture would only stay black
                    val bound = provider.bindToLifecycle(lifecycleOwner, camera, preview, analysis)
                    // exposure and focus on the middle, where the code is: a bright screen is otherwise washed out
                    val middle = SurfaceOrientedMeteringPointFactory(1f, 1f).createPoint(0.5f, 0.5f, 0.3f)
                    runCatching {
                        bound.cameraControl.startFocusAndMetering(
                            FocusMeteringAction.Builder(middle, FocusMeteringAction.FLAG_AE or FocusMeteringAction.FLAG_AF)
                                .disableAutoCancel().build(),
                        )
                    }
                    // and darker by steps, for cameras that keep metering the whole (dark) picture: 0, -1, -2, -3 EV
                    val exposure = bound.cameraInfo.exposureState
                    val steps = if (exposure.isExposureCompensationSupported) {
                        exposureSteps(exposure.exposureCompensationRange.lower, exposure.exposureCompensationRange.upper, exposure.exposureCompensationStep.toDouble())
                    } else listOf(0)
                    if (steps.size > 1) {
                        var next = 1
                        val darker = object : Runnable {
                            override fun run() {
                                runCatching { bound.cameraControl.setExposureCompensationIndex(steps[next]) }
                                next = (next + 1) % steps.size
                                view.postDelayed(this, EXPOSURE_STEP_MS)
                            }
                        }
                        cycling.getAndSet(view to darker)?.let { (v, r) -> v.removeCallbacks(r) }
                        view.postDelayed(darker, EXPOSURE_STEP_MS)
                    }
                    val state = bound.cameraInfo.cameraState
                    watched.set(state)
                    state.observe(lifecycleOwner) { now ->
                        val code = now.error?.code ?: return@observe
                        // what CameraX tries again on its own gets a moment (the camera app is just closing)
                        view.postDelayed({ if (watched.get() === state && state.value?.error != null) latestError.value() }, cameraPatience(code))
                    }
                } catch (e: Exception) {
                    // no camera, a camera in use by another app, or CameraX could not start: say so instead of crashing
                    android.util.Log.w("StarkLLM", "camera for the QR code", e)
                    latestError.value()
                }
            }, ContextCompat.getMainExecutor(ctx))
            view
        },
    )

    DisposableEffect(Unit) {
        onDispose {
            watched.get()?.removeObservers(lifecycleOwner)
            cycling.getAndSet(null)?.let { (v, r) -> v.removeCallbacks(r) }
            watched.set(null)
            runCatching { providerFuture.get().unbindAll() }
            analyzer.shutdown()
        }
    }
}

/** how long an error of the camera must last before the scanner gives up: CameraX tries some again on its own */
internal fun cameraPatience(code: Int): Long = when (code) {
    CameraState.ERROR_CAMERA_IN_USE, CameraState.ERROR_MAX_CAMERAS_IN_USE, CameraState.ERROR_OTHER_RECOVERABLE_ERROR -> 3_000L
    else -> 0L
}

/** how long each exposure step lasts: the camera needs a few frames to settle */
internal const val EXPOSURE_STEP_MS = 1_000L

/**
 * The exposure compensation indexes the scanner goes through: as set, then about 1, 2 and 3 stops darker, as far as
 * the camera allows ([evPerStep]: stops a step of the index). A camera without exposure compensation: only 0.
 */
internal fun exposureSteps(lower: Int, upper: Int, evPerStep: Double): List<Int> {
    if (lower >= upper || evPerStep <= 0.0 || lower > 0) return listOf(0)
    return listOf(0.0, -1.0, -2.0, -3.0).map { Math.round(it / evPerStep).toInt().coerceIn(lower, minOf(upper, 0)) }.distinct()
}

private val HINTS = mapOf(DecodeHintType.TRY_HARDER to true)

/** one way of turning brightness into black and white */
internal typealias QrWay = (LuminanceSource) -> BinaryBitmap
internal val LOCAL_THRESHOLD: QrWay = { BinaryBitmap(HybridBinarizer(it)) }
internal val ONE_THRESHOLD: QrWay = { BinaryBitmap(GlobalHistogramBinarizer(it)) }
internal val QR_WAYS = listOf(LOCAL_THRESHOLD, ONE_THRESHOLD)

private fun decode(image: ImageProxy, reader: QRCodeReader): String? {
    val plane = image.planes[0]
    val buffer = plane.buffer
    val data = ByteArray(buffer.remaining()).also { buffer.get(it) }
    return qrInFrame(data, plane.rowStride, image.width, image.height, reader)
}

/**
 * The QR code in a camera frame's brightness plane: the whole frame first, then its middle square (where the user
 * points the phone; the code fills more of it). Each part is read with the local threshold first, then with one
 * threshold for the whole part, which still finds a code on a very bright screen where the local one sees only white;
 * [everyTriple]: when the usual reading fails, each likely three of corner marks is tried.
 */
internal fun qrInFrame(
    data: ByteArray, rowStride: Int, w: Int, h: Int, reader: QRCodeReader = QRCodeReader(), ways: List<QrWay> = QR_WAYS,
    everyTriple: Boolean = true,
): String? {
    val side = minOf(w, h) * 3 / 4
    val areas = listOf(intArrayOf(0, 0, w, h), intArrayOf((w - side) / 2, (h - side) / 2, side, side))
    for (a in areas) {
        val source = PlanarYUVLuminanceSource(data, rowStride, h, a[0], a[1], a[2], a[3], false)
        for (way in ways) {
            val bits = way(source)
            try {
                return reader.decode(bits, HINTS).text
            } catch (e: ReaderException) {
                // not found this way: in a large code a shape in the data can look like a corner mark, and the reader
                // then measures from the wrong three marks; the multi reader tries each likely three
                if (everyTriple) runCatching { QRCodeMultiReader().decodeMultiple(bits, HINTS).firstOrNull()?.text }.getOrNull()?.let { return it }
            } finally {
                reader.reset()
            }
        }
    }
    return null
}
