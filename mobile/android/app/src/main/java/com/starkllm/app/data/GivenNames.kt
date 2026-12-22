package com.starkllm.app.data

/*
 * Names the app on the PC gives itself. Every device shows them in its own language (the PC's page: utils/givenNames.js).
 * "New Chat" and "Workspace 3" are stored in English, the first workspace ("My documents") in the language StarkLLM on
 * the PC had then. A name the user wrote is never changed. The tables are the same as on the PC (givenNames.test.mjs).
 */

private val MY_DOCUMENTS = setOf(
    "My documents", "Meine Dokumente", "Mes documents", "Mis documentos", "I miei documenti", "Belgelerim",
    "\u0645\u0633\u062a\u0646\u062f\u0627\u062a\u064a", "\u0627\u0633\u0646\u0627\u062f \u0645\u0646",
    "\u6211\u7684\u6587\u6863", "\u30de\u30a4\u30c9\u30ad\u30e5\u30e1\u30f3\u30c8",
)
private val NEW_CHAT = setOf(
    "New Chat", "Neuer Chat", "Nouvelle conversation", "Nueva conversaci\u00f3n", "Nuova chat", "Yeni Sohbet",
    "\u0645\u062d\u0627\u062f\u062b\u0629 \u062c\u062f\u064a\u062f\u0629",
    "\u06af\u0641\u062a\u06af\u0648\u06cc \u062c\u062f\u06cc\u062f", "\u65b0\u5bf9\u8bdd",
    "\u65b0\u3057\u3044\u30c1\u30e3\u30c3\u30c8",
)
private val GIVEN_WORKSPACE = Regex("Workspace ([0-9]{1,4})")

/** Whether a chat has no title of its own yet */
fun isGivenTitle(title: String): Boolean = title.trim().let { it.isEmpty() || it in NEW_CHAT || it == "Untitled Chat" }

/** Whether this is the first workspace as the PC named it, in any language */
fun isMyDocuments(name: String): Boolean = name in MY_DOCUMENTS

/** The number of a workspace the PC named ("3" of "Workspace 3"); null: the user named it */
fun givenWorkspaceNumber(name: String): String? = GIVEN_WORKSPACE.matchEntire(name)?.groupValues?.get(1)
