package com.starkllm.app.ui

import com.starkllm.app.R
import com.starkllm.app.UiState
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.newestChats
import com.starkllm.app.recentSources
import com.starkllm.app.withChats
import com.starkllm.app.data.RecentChat
import com.starkllm.app.data.Workspace
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneId

/** The chat list of the drawer (chat page F on the phone): one workspace, pinned first, then by day */
class ChatListTest {
    private val berlin = ZoneId.of("Europe/Berlin")
    private val today = LocalDate.of(2026, 12, 15)
    private val letters = Workspace(1, "Briefe")
    private val other = Workspace(2, "Versicherungen")
    private fun chat(ws: Workspace, id: Int, title: String, at: String, pinned: Boolean = false) = RecentChat(ws, ChatSummary(id, title, pinned, at))

    private val recent = listOf(
        chat(letters, 1, "Stadtwerke Nachzahlung", "2026-12-15T08:00:00"),
        chat(letters, 2, "Steuerbescheid", "2026-12-14T12:00:00.123456"),
        chat(letters, 3, "Mietvertrag", "2026-11-02T09:00:00Z"),
        chat(letters, 4, "Wichtig", "2026-10-01T09:00:00", pinned = true),
        chat(other, 5, "Kfz-Versicherung", "2026-12-15T07:00:00"),
        // 23:30 UTC on the 14th is 00:30 on the 15th in Berlin: today there
        chat(letters, 6, "Nach Mitternacht", "2026-12-14T23:30:00"),
    )

    @Test
    fun pinnedFirstThenTodayYesterdayEarlierOfTheChosenWorkspaceOnly() {
        val groups = chatGroups(recent, 1, "", today, berlin)
        assertEquals(listOf(ChatDay.PINNED, ChatDay.TODAY, ChatDay.YESTERDAY, ChatDay.EARLIER), groups.map { it.first })
        assertEquals(listOf(4), groups[0].second.map { it.chat.id })
        // newest first by the PC's time: 08:00 UTC on the 15th is after 23:30 UTC on the 14th
        assertEquals(listOf(1, 6), groups[1].second.map { it.chat.id })
        assertEquals(listOf(2), groups[2].second.map { it.chat.id })
        assertEquals(listOf(3), groups[3].second.map { it.chat.id })
    }

    @Test
    fun theSearchKeepsMatchingTitlesAndLeavesEmptyGroupsOut() {
        val groups = chatGroups(recent, 1, "  steuer ", today, berlin)
        assertEquals(listOf(ChatDay.YESTERDAY), groups.map { it.first })
        assertEquals(emptyList<Pair<ChatDay, List<RecentChat>>>(), chatGroups(recent, 1, "nichts", today, berlin))
    }

    @Test
    fun anUnreadableTimeIsEarlier() {
        assertNull(localDayOf("gestern", berlin))
        assertEquals(LocalDate.of(2026, 12, 14), localDayOf("2026-12-14", berlin))
        val groups = chatGroups(listOf(chat(letters, 9, "x", "")), 1, "", today, berlin)
        assertEquals(listOf(ChatDay.EARLIER), groups.map { it.first })
    }

    // #672: a PC with many workspaces (oldest first); the chosen one was the eleventh, its chats were never read
    @Test
    fun theChosenWorkspaceIsAlwaysReadThenTheNewestOthers() {
        val all = (1..12).map { Workspace(it, "ws$it") }
        assertEquals(listOf(11, 12, 10, 9, 8, 7, 6, 5), recentSources(all, 11).map { it.id })
        // nothing chosen yet: the drawer shows the first workspace, so that one is read
        assertEquals(listOf(1, 12, 11), recentSources(all, null, max = 3).map { it.id })
        assertEquals(listOf(1, 3), recentSources(listOf(Workspace(1), Workspace(3)), 7).map { it.id })
        assertEquals(emptyList<Workspace>(), recentSources(emptyList(), 1))
    }

    @Test
    fun allChatsOfTheChosenWorkspaceStayBesideTheNewestOfAll() {
        val busy = (1..5).map { chat(other, 100 + it, "neu $it", "2026-12-16T0$it:00:00") }
        val mine = listOf(chat(letters, 1, "Hallo", "2026-12-10T08:00:00"), chat(letters, 2, "Test PR669 offline", "2026-12-09T08:00:00"))
        val kept = newestChats(mine + busy, chosenId = 1, max = 3)
        assertEquals(listOf(105, 104, 103, 1, 2), kept.map { it.chat.id })
        assertEquals(listOf(1, 2), chatGroups(kept, 1, "", today, berlin).flatMap { g -> g.second.map { it.chat.id } })
        assertEquals(listOf(105, 104, 103), newestChats(mine + busy, chosenId = 9, max = 3).map { it.chat.id })
    }

    // the tablet test of #673: offline the drawer said "no chats in this workspace" although it had never read them
    @Test
    fun noChatsIsSaidOnlyOfAWorkspaceWhoseChatsWereRead() {
        val start = UiState(workspaces = listOf(letters, other), workspaceId = 1)
        assertEquals(R.string.chats_unread, noChatsText(start))
        assertEquals(R.string.loading, noChatsText(start.copy(checking = true)))
        assertEquals("no workspaces known either", R.string.chats_unread, noChatsText(UiState()))
        val read = start.withChats(listOf(letters to emptyList(), other to null), chosenId = 1)
        assertEquals(R.string.no_chats, noChatsText(read))
        assertEquals("the PC did not give the chats of this one", R.string.chats_unread, noChatsText(read.copy(workspaceId = 2)))
        val some = start.withChats(listOf(letters to listOf(ChatSummary(4, "Hallo", createdAt = "2026-12-15T08:00:00")), other to emptyList()), chosenId = 2)
        assertEquals(listOf(4), some.recent.map { it.chat.id })
        assertEquals(setOf(1, 2), some.chatsRead)
        // a search that finds nothing is not "no chats" when there are some, and is when there are none
        assertEquals(R.string.no_chat_found, noChatsText(some.copy(workspaceId = 1), "Miete"))
        assertEquals(R.string.no_chats, noChatsText(some.copy(workspaceId = 2), "Miete"))
        // the PC is gone now: what was read before stays, in the drawer and as known
        val gone = some.withChats(listOf(letters to null, other to null), chosenId = 2)
        assertEquals(listOf(4), gone.recent.map { it.chat.id })
        assertEquals(setOf(1, 2), gone.chatsRead)
    }
}
