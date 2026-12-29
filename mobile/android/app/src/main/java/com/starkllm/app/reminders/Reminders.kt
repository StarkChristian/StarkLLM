package com.starkllm.app.reminders

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.starkllm.app.MainActivity
import com.starkllm.app.R
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.LinkStore
import com.starkllm.app.data.RECENT_OVERDUE_DAYS
import com.starkllm.app.data.StarkApi
import com.starkllm.app.data.openDeadlines
import com.starkllm.app.data.phoneToday
import com.starkllm.app.ui.AppLanguage
import com.starkllm.app.widget.DeadlinesWidget
import java.util.concurrent.TimeUnit

/**
 * Deadline reminders without a cloud push service: every few hours the phone asks the paired PC for its deadlines
 * (only works on the home network) and shows a reminder for what is overdue, due today or within a week, once a day per
 * deadline. When the PC cannot be reached (switched off, or the phone is away from home), the reminders come from the
 * list last read from it, kept on the phone and counted again for today ([remindFrom]). It also refreshes the
 * home-screen widget.
 */
object Reminders {
    private const val WORK = "deadline-reminders"
    const val CHANNEL = "deadlines"

    fun schedule(context: Context) {
        keep(context)
        // and once right away, so that switching it on shows at once what is due
        WorkManager.getInstance(context).enqueueUniqueWork("$WORK-now", ExistingWorkPolicy.REPLACE, OneTimeWorkRequestBuilder<ReminderWorker>().build())
    }

    /**
     * The work every few hours, without the "now" run. No network needed: without one the reminders come from the
     * deadlines kept on the phone. UPDATE replaces the work of older versions, which waited for a network and so never
     * ran with the phone offline, and keeps its timing.
     */
    fun keep(context: Context) {
        val request = PeriodicWorkRequestBuilder<ReminderWorker>(3, TimeUnit.HOURS).build()
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(WORK, ExistingPeriodicWorkPolicy.UPDATE, request)
    }

    fun cancel(context: Context) {
        WorkManager.getInstance(context).cancelUniqueWork(WORK)
    }

    fun channel(context: Context) {
        val manager = context.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            // in the app's language (below Android 13 the system's context has the phone's)
            NotificationChannel(CHANNEL, AppLanguage.wrap(context).getString(R.string.channel_deadlines), NotificationManager.IMPORTANCE_DEFAULT)
        )
    }
}

class ReminderWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val prefs = AppPrefs(applicationContext)
        DeadlinesWidget.update(applicationContext)      // counted again for today, also when the PC cannot be reached
        val link = LinkStore(applicationContext).current() ?: return Result.success()
        val read = runCatching { StarkApi(link).deadlines() }.getOrNull()      // null: PC off, or not at home
        // another PC is used now, or this one was unpaired while it was asked
        if (LinkStore(applicationContext).current()?.id != link.id) return Result.success()
        val open = remindFrom(prefs, read?.deadlines) ?: return Result.success()
        if (read != null) DeadlinesWidget.update(applicationContext)
        if (!prefs.reminders) return Result.success()
        val today = phoneToday().toString()        // the phone's day, with or without the PC
        val allowed = ContextCompat.checkSelfPermission(applicationContext, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        if (!allowed) return Result.success()
        Reminders.channel(applicationContext)
        val open_ = PendingIntent.getActivity(
            applicationContext, 1,
            Intent(applicationContext, MainActivity::class.java).putExtra(MainActivity.EXTRA_OPEN, MainActivity.OPEN_DEADLINES),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        // the texts in the app's language, not the phone's (Android 12, tablet test 22 Dec 2026)
        val words = AppLanguage.wrap(applicationContext)
        // on the lock screen only "a deadline reminder": sender, amount and text are seen after unlocking the phone
        val redacted = NotificationCompat.Builder(applicationContext, Reminders.CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_starkllm)
            .setContentTitle(words.getString(R.string.reminder_public_title))
            .setContentText(words.getString(R.string.reminder_public_text))
            .build()
        val now = System.currentTimeMillis()
        val shown = runCatching { applicationContext.getSystemService(NotificationManager::class.java).activeNotifications.map { it.id }.toSet() }
            .getOrDefault(emptySet())
        val top = toRemind(open).take(5)
        val fresh = top.filter { !prefs.alreadyReminded(it.key, today) }.map { it.key }.toSet()
        for ((d, place) in postingOrder(toPost(top, fresh, shown))) {
            val whenText = when (d.state) {
                "overdue" -> words.getString(R.string.deadline_overdue)
                "today" -> words.getString(R.string.deadline_today)
                else -> com.starkllm.app.ui.Words.digits(words.resources.getQuantityString(R.plurals.deadline_in_days, d.days, d.days),
                    words.resources.configuration.locales[0])
            }.replaceFirstChar { it.uppercase() }       // "In 4 Tagen: ..." at the start of the title
            val title = listOfNotNull(d.sender ?: d.title ?: d.filename,
                d.amount?.let { com.starkllm.app.ui.Words.amount(it, words.resources.configuration.locales[0]) }).joinToString(" · ")
            val n = NotificationCompat.Builder(applicationContext, Reminders.CHANNEL)
                .setSmallIcon(R.drawable.ic_stat_starkllm)
                .setContentTitle("$whenText: $title")
                .setContentText(d.text)
                .setStyle(NotificationCompat.BigTextStyle().bigText(d.text))
                .setContentIntent(open_)
                .setWhen(now - place * 1000L)        // the most pressing has the latest time: on top of the shade
                .setSortKey(place.toString().padStart(2, '0')) // and first when Android bundles the reminders (sort keys go up)
                .setSilent(d.key !in fresh)          // put back in its place: no second sound
                .setAutoCancel(true)
                .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
                .setPublicVersion(redacted)
                .build()
            runCatching { NotificationManagerCompat.from(applicationContext).notify(d.key.hashCode(), n) }
            prefs.markReminded(d.key, today)
        }
        return Result.success()
    }
}

/**
 * The open deadlines the reminders come from, most pressing first. A list just [read] from the PC is kept on the phone
 * (encrypted, AppPrefs.cachedDeadlines) and used; when the PC could not be read, the list kept from the last read is
 * used, its days and states counted again for today on the phone, so a deadline that was "in 3 days" is "today" three
 * days later with the PC switched off. null: no list of the PC in use was ever kept (nothing to remind of).
 */
internal fun remindFrom(prefs: AppPrefs, read: List<Deadline>?): List<Deadline>? {
    if (read != null) prefs.cachedDeadlines = openDeadlines(read)
    return if (prefs.deadlinesKept) prefs.cachedDeadlines else null
}

/**
 * What a reminder is shown for, most pressing first: due today, then the next days, then what became overdue in the
 * last two weeks (newest first). Older overdue items stay on the deadlines page but get no new notification
 * (tablet round, 14 Dec 2026: five old overdue lines from February to November hid the invoice due today).
 */
internal fun toRemind(open: List<Deadline>): List<Deadline> = openDeadlines(open).filter {
    it.state == "today" || it.state == "soon" || (it.state == "overdue" && kotlin.math.abs(it.days) <= RECENT_OVERDUE_DAYS)
}

/**
 * The reminders to post now, most pressing first, in the one order of the home card (PRESSING_FIRST): the new ones of
 * today and, when there is a new one, the earlier ones still in the shade again, so the whole shade follows that order.
 * Posted alone, a new reminder got the newest time and went on top of the earlier ones (tablet round 15 Dec 2026).
 * Reminders the user swiped away are not brought back.
 */
internal fun toPost(top: List<Deadline>, fresh: Set<String>, shownIds: Set<Int>): List<Deadline> =
    if (fresh.isEmpty()) emptyList() else top.filter { it.key in fresh || it.key.hashCode() in shownIds }

/**
 * The shade shows the newest notification on top, so the reminders are posted least pressing first, each a second
 * apart: what is due today is posted last and gets the latest time (#573, tablet round 14 Dec 2026: posted first, the
 * invoice due today was the last line in the shade). Returns (deadline, place) in posting order; place 0 is the most
 * pressing.
 */
internal fun postingOrder(pressingFirst: List<Deadline>): List<Pair<Deadline, Int>> =
    pressingFirst.withIndex().reversed().map { (i, d) -> d to i }
