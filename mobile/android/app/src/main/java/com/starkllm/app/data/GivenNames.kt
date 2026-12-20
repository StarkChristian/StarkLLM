package com.starkllm.app.data

/*
 * Names the app on the PC gives itself. It stores them in English ("New Chat", "Workspace 3") and every device shows
 * them in its own language (the PC's page: utils/givenNames.js). A name the user wrote is never changed.
 */

private val GIVEN_WORKSPACE = Regex("Workspace ([0-9]{1,4})")

/** Whether a chat has no title of its own yet */
fun isGivenTitle(title: String): Boolean = title.isBlank() || title == "New Chat" || title == "Untitled Chat"

/** The number of a workspace the PC named ("3" of "Workspace 3"); null: the user named it */
fun givenWorkspaceNumber(name: String): String? = GIVEN_WORKSPACE.matchEntire(name)?.groupValues?.get(1)
