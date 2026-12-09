package com.starkllm.app.ui

import android.content.Context
import android.os.Build
import android.util.DisplayMetrics
import android.view.WindowManager
import kotlin.math.min
import kotlin.math.roundToInt

/** From this smallest width on, a device is a tablet (or an unfolded foldable): res/values-sw600dp says "device" */
internal const val TABLET_DP = 600

/**
 * The smallest width of the device's whole screen in dp, whatever size the app's window has now. Android picks the
 * "-sw600dp" resources by the window: a tablet in split screen would call itself "phone" (AppLanguage.wrap gives the
 * resources this width instead). 0 when it cannot be read.
 */
internal fun deviceSmallestWidthDp(context: Context): Int = runCatching {
    val windows = context.getSystemService(WindowManager::class.java)
    val (width, height) = if (Build.VERSION.SDK_INT >= 30) {
        windows.maximumWindowMetrics.bounds.let { it.width() to it.height() }
    } else {
        val whole = DisplayMetrics()
        @Suppress("DEPRECATION")
        windows.defaultDisplay.getRealMetrics(whole)
        whole.widthPixels to whole.heightPixels
    }
    (min(width, height) / context.resources.displayMetrics.density).roundToInt()
}.getOrDefault(0)
