package com.starkllm.app.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.starkllm.app.R
import com.starkllm.app.data.RecentChat
import com.starkllm.app.data.isGivenTitle
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.ZoneOffset

/**
 * The title of a chat as the app shows it. A chat without a question yet, or of a picture only, has an English name the PC
 * gave it by itself ("New Chat", "Image"; backend chat.py): it is said in the app's language. What a person wrote stays.
 */
@Composable
internal fun chatTitle(title: String): String = when {
    isGivenTitle(title) -> stringResource(R.string.new_chat)
    title.trim() == "Image" -> stringResource(R.string.src_photo)
    else -> bidi(title)
}

/** The groups of the chat list in the drawer (chat page F on the phone): pinned first, then by the day they began */
enum class ChatDay { PINNED, TODAY, YESTERDAY, EARLIER }

/**
 * The day a chat began on this phone: the PC writes its times in UTC ("2026-12-14T21:40:05.123456", sometimes with a
 * "Z"), so a chat begun at 00:30 in Berlin is "today" there. null: a time the app cannot read (then "Earlier").
 */
internal fun localDayOf(createdAt: String, zone: ZoneId): LocalDate? = runCatching {
    val t = createdAt.trim().replace(' ', 'T')
    if (t.length <= 10) LocalDate.parse(t)
    else LocalDateTime.parse(t.take(19)).atOffset(ZoneOffset.UTC).atZoneSameInstant(zone).toLocalDate()
}.getOrNull()

/**
 * The chats of one workspace for the drawer, grouped and in order (newest first in each group); [query] keeps the chats
 * whose title contains it (case ignored). Empty groups are left out.
 */
internal fun chatGroups(
    recent: List<RecentChat>,
    workspaceId: Int?,
    query: String,
    today: LocalDate,
    zone: ZoneId,
): List<Pair<ChatDay, List<RecentChat>>> {
    val q = query.trim()
    val mine = recent.filter { (workspaceId == null || it.workspace.id == workspaceId) && (q.isEmpty() || it.chat.title.contains(q, ignoreCase = true)) }
        .sortedByDescending { it.chat.createdAt }
    fun dayOf(r: RecentChat): ChatDay = when {
        r.chat.pinned -> ChatDay.PINNED
        else -> when (localDayOf(r.chat.createdAt, zone)) {
            today -> ChatDay.TODAY
            today.minusDays(1) -> ChatDay.YESTERDAY
            else -> ChatDay.EARLIER
        }
    }
    val byDay = mine.groupBy(::dayOf)
    return ChatDay.entries.mapNotNull { d -> byDay[d]?.let { d to it } }
}
