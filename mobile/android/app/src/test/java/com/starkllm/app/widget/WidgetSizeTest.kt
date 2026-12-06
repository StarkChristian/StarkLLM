package com.starkllm.app.widget

import android.content.Context
import android.view.View
import android.widget.FrameLayout
import android.widget.RemoteViews
import android.widget.TextView
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.R
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(AndroidJUnit4::class)
@Config(sdk = [36], qualifiers = "de-w411dp-h891dp-port-420dpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class WidgetSizeTest {
    private val lines = List(3) { "\u25CF 29.11.2026  Stadtwerke Musterstadt Energie- und Wasserversorgung GmbH · 486,00 EUR" }

    /** the widget drawn at its size, with the rows that [DeadlinesWidget.rowsThatFit] lets through: the lowest edge in px */
    private fun lowest(context: Context, rows: Int, w: Int, h: Int): Pair<Int, Int> {
        val d = context.resources.displayMetrics.density
        val ids = listOf(R.id.widget_row1, R.id.widget_row2, R.id.widget_row3)
        val views = RemoteViews(context.packageName, R.layout.widget_deadlines)
        views.setViewVisibility(R.id.widget_empty, View.GONE)
        views.setTextViewTextSize(R.id.widget_title, 2, DeadlinesWidget.textSp(context, 14f))
        ids.forEachIndexed { i, id ->
            views.setTextViewTextSize(id, 2, DeadlinesWidget.textSp(context, 13f))
            views.setViewVisibility(id, if (i < rows) View.VISIBLE else View.GONE)
            views.setTextViewText(id, lines[i])
        }
        val root = views.apply(context, FrameLayout(context))
        root.measure(View.MeasureSpec.makeMeasureSpec((w * d).toInt(), View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
        root.layout(0, 0, root.measuredWidth, root.measuredHeight)
        val bottom = ids.take(rows).maxOf { root.findViewById<TextView>(it).bottom }
        return bottom to (h * d).toInt()
    }

    @Test
    fun atEveryTextSizeTheShownDeadlinesAreInsideTheFrame() {
        for (scale in listOf(1f, 1.3f, 2f)) {
            RuntimeEnvironment.setFontScale(scale)
            val context = ApplicationProvider.getApplicationContext<Context>()
            for ((w, h) in listOf(180 to 110, 260 to 110, 250 to 180, 352 to 339)) {
                val rows = DeadlinesWidget.rowsThatFit(context, lines, w, h)
                assertTrue(rows in 1..3)
                val (bottom, frame) = lowest(context, rows, w, h)
                println("widget $w x $h, text $scale: $rows rows, $bottom of $frame px")
                assertTrue("text $scale, $w x $h: $rows rows end at $bottom of $frame", bottom <= frame)
            }
        }
    }

    @Test
    fun aLargeWidgetStillShowsThree() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        assertEquals(3, DeadlinesWidget.rowsThatFit(context, lines, 352, 339))
        assertEquals(1, DeadlinesWidget.rowsThatFit(context, lines, 100, 40))
    }

    @Test
    fun theTextStopsGrowing() {
        RuntimeEnvironment.setFontScale(1.2f)
        assertEquals(13f, DeadlinesWidget.textSp(ApplicationProvider.getApplicationContext(), 13f), 0.01f)
        RuntimeEnvironment.setFontScale(2f)
        assertEquals(13f * 1.3f / 2f, DeadlinesWidget.textSp(ApplicationProvider.getApplicationContext(), 13f), 0.01f)
    }
}
