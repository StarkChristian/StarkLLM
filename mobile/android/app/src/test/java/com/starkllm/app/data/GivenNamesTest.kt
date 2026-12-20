package com.starkllm.app.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Only a name that is, letter for letter, one the PC gives is translated */
class GivenNamesTest {
    @Test
    fun titlesThePcGives() {
        listOf("", " ", "New Chat", "Untitled Chat").forEach { assertTrue(it, isGivenTitle(it)) }
        listOf("New chat", "New Chat 2", "New Chat about taxes", "Steuer").forEach { assertFalse(it, isGivenTitle(it)) }
    }

    @Test
    fun workspacesThePcNames() {
        assertEquals("3", givenWorkspaceNumber("Workspace 3"))
        listOf("", "Workspace", "workspace 3", "My Workspace 3", "Workspace 3b", "Workspace Berlin").forEach { assertNull(it, givenWorkspaceNumber(it)) }
    }
}
