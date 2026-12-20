package com.starkllm.app.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.stringResource
import com.starkllm.app.R
import com.starkllm.app.data.givenWorkspaceNumber
import com.starkllm.app.data.isMyDocuments

/** The name of a workspace as it is shown: one the PC gave ("Workspace 3", "My documents") in the language of the app */
@Composable
internal fun workspaceName(name: String): String =
    if (isMyDocuments(name)) stringResource(R.string.my_documents)
    else givenWorkspaceNumber(name)?.let { stringResource(R.string.workspace_numbered, Words.number(it, LocalConfiguration.current.locales[0])) } ?: bidi(name)
