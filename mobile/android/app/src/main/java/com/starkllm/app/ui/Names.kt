package com.starkllm.app.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.starkllm.app.R
import com.starkllm.app.data.givenWorkspaceNumber
import com.starkllm.app.data.isGivenTitle

/** The title of a chat as it is shown: one the PC gave ("New Chat") in the language of the app */
@Composable
fun chatTitle(title: String): String = if (isGivenTitle(title)) stringResource(R.string.new_chat) else title

/** The name of a workspace as it is shown: one the PC gave ("Workspace 3") in the language of the app */
@Composable
fun workspaceName(name: String): String =
    givenWorkspaceNumber(name)?.let { stringResource(R.string.workspace_numbered, it) } ?: name
