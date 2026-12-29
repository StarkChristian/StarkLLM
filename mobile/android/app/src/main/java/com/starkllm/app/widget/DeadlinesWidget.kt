package com.starkllm.app.widget

import android.util.TypedValue
import android.text.TextUtils
import android.text.TextPaint
import android.text.StaticLayout
import android.os.Bundle
import android.graphics.Typeface
import android.graphics.Paint
import android.content.res.Configuration
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.view.View
import android.widget.RemoteViews
import com.starkllm.app.MainActivity
import com.starkllm.app.R
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.Deadline
import com.starkllm.app.ui.AppLanguage
import com.starkllm.app.ui.Dates

/**
 * Home-screen widget: the next three open deadlines, from what the app last read from the PC (no network here). With
 * the app lock on it shows only how many are open: sender, amount and text would be readable without unlocking the app.
 * With nothing read yet, or kept deadlines that can no longer be read, it asks to open the app (never "none are open").
 * After a restart Android runs the app, this widget and the reminders only once the phone was unlocked; until then a
 * launcher that shows the widget has only its layout, with the same words.
 */
class DeadlinesWidget : AppWidgetProvider() {
    /** a new day (or a changed clock or time zone): the days left are counted again, also when the app is not running */
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action in CLOCK_ACTIONS) update(context) else super.onReceive(context, intent)
    }

    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) = render(context, manager, ids)

    // made larger or smaller: more or fewer deadlines fit
    override fun onAppWidgetOptionsChanged(context: Context, manager: AppWidgetManager, id: Int, options: Bundle) = render(context, manager, intArrayOf(id))

    companion object {
        private val CLOCK_ACTIONS = setOf(Intent.ACTION_DATE_CHANGED, Intent.ACTION_TIME_CHANGED, Intent.ACTION_TIMEZONE_CHANGED)
        private val ROWS = listOf(R.id.widget_row1, R.id.widget_row2, R.id.widget_row3)

        fun update(context: Context) {
            val manager = AppWidgetManager.getInstance(context)
            // the home screen's widget and the one on the Galaxy Z Flip's cover screen (CoverDeadlinesWidget)
            for (kind in listOf(DeadlinesWidget::class.java, CoverDeadlinesWidget::class.java)) {
                val ids = manager.getAppWidgetIds(ComponentName(context, kind))
                if (ids.isNotEmpty()) render(context, manager, ids)
            }
        }

        fun line(context: Context, d: Deadline): String {
            val date = Dates.deadline(d.date, context.resources.configuration.locales[0], AppPrefs(context).calendar)
            // sender and amount as isolates: a German sender and "12,00 EUR" keep their order in a Persian line
            val locale = context.resources.configuration.locales[0]
            val what = com.starkllm.app.ui.Words.parts(listOfNotNull(d.sender ?: d.title ?: d.filename, d.amount?.let { com.starkllm.app.ui.Words.amount(it, locale) }), locale)
            val mark = if (d.state == "overdue" || d.state == "today") "● " else ""
            return "$mark$date  $what"
        }

        private const val LARGEST = 1.3f

        /** the size in sp that comes out as at most [sp] at LARGEST */
        internal fun textSp(context: Context, sp: Float): Float {
            val scale = context.resources.configuration.fontScale
            return if (scale > LARGEST) sp * LARGEST / scale else sp
        }

        /** width and height in dp of the widget as it is now; 180 x 110 (its smallest) when the launcher does not say */
        private fun sizeOf(context: Context, o: Bundle?): Pair<Int, Int> {
            val upright = context.resources.configuration.orientation != Configuration.ORIENTATION_LANDSCAPE
            fun get(key: String, other: Int) = (o?.getInt(key) ?: 0).takeIf { it > 0 } ?: other
            return if (upright) get(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 180) to get(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 110)
            else get(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH, 180) to get(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, 110)
        }

        /** how many of the lines are seen whole (each on one or two lines of text); at least one */
        internal fun rowsThatFit(context: Context, lines: List<String>, widthDp: Int, heightDp: Int): Int {
            val m = context.resources.displayMetrics
            fun dp(v: Float) = v * m.density
            fun paint(sp: Float, bold: Boolean = false) = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
                textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, textSp(context, sp), m)
                if (bold) typeface = Typeface.DEFAULT_BOLD
            }
            fun height(text: String, p: TextPaint, most: Int) =
                StaticLayout.Builder.obtain(text, 0, text.length, p, dp(widthDp - 28f).toInt().coerceAtLeast(1)).setMaxLines(most)
                    .setEllipsize(TextUtils.TruncateAt.END).build().height
            var left = dp(heightDp - 28f) - maxOf(dp(18f), height(context.getString(R.string.nav_deadlines), paint(14f, bold = true), 1).toFloat())
            var n = 0
            for (line in lines.take(ROWS.size)) {
                left -= dp(8f) + height(line, paint(13f), 2)
                if (left < 0) break
                n++
            }
            return n.coerceAtLeast(1)
        }

        internal fun render(system: Context, manager: AppWidgetManager, ids: IntArray) {
            // the app's language, not the phone's: below Android 13 a widget has the system's context, and the home
            // screen fills the layout's own words in the phone's language (Android 12, tablet test 22 Dec 2026)
            val context = AppLanguage.wrap(system)
            val prefs = AppPrefs(context)
            val all = prefs.cachedDeadlines
            val empty = if (all.isEmpty() && !prefs.deadlinesKept) R.string.widget_unread else R.string.no_deadlines
            val lines = if (prefs.appLock) {
                if (all.isEmpty()) emptyList() else listOf(com.starkllm.app.ui.Words.digits(context.resources.getQuantityString(R.plurals.widget_locked, all.size, all.size), context.resources.configuration.locales[0]))
            } else {
                all.take(3).map { line(context, it) }
            }
            val open = PendingIntent.getActivity(
                context, 2,
                Intent(context, MainActivity::class.java).putExtra(MainActivity.EXTRA_OPEN, MainActivity.OPEN_DEADLINES),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
            )
            for (id in ids) {
                val views = RemoteViews(context.packageName, R.layout.widget_deadlines)
                views.setOnClickPendingIntent(R.id.widget_root, open)
                views.setTextViewText(R.id.widget_title, context.getString(R.string.nav_deadlines))
                views.setInt(R.id.widget_root, "setLayoutDirection", if (AppLanguage.rtl(context)) View.LAYOUT_DIRECTION_RTL else View.LAYOUT_DIRECTION_LTR)
                views.setTextViewText(R.id.widget_empty, context.getString(empty))
                views.setViewVisibility(R.id.widget_empty, if (lines.isEmpty()) View.VISIBLE else View.GONE)
                val size = sizeOf(context, manager.getAppWidgetOptions(id))
                val shown = lines.take(rowsThatFit(context, lines, size.first, size.second))
                // a widget does not grow with its text: the text stops growing at LARGEST
                val unit = TypedValue.COMPLEX_UNIT_SP
                views.setTextViewTextSize(R.id.widget_title, unit, textSp(context, 14f))
                views.setTextViewTextSize(R.id.widget_empty, unit, textSp(context, 13f))
                ROWS.forEach { views.setTextViewTextSize(it, unit, textSp(context, 13f)) }
                ROWS.forEachIndexed { i, row ->
                    val text = shown.getOrNull(i)
                    views.setViewVisibility(row, if (text == null) View.GONE else View.VISIBLE)
                    if (text != null) views.setTextViewText(row, text)
                }
                manager.updateAppWidget(id, views)
            }
        }
    }
}
