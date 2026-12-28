package com.starkllm.app.screens

import java.io.File

/**
 * Facts the store and website pictures show, read from the repository instead of written into the test, so a picture
 * never shows an old version or model: the StarkLLM version of the computer app (desktop/package.json) and the AI
 * model StarkLLM on the computer uses unless the user picks another (backend/app/core/config.py).
 */
internal object RepoFacts {
    private val root: File by lazy {
        generateSequence(File(System.getProperty("user.dir")).absoluteFile) { it.parentFile }
            .firstOrNull { File(it, "desktop/package.json").isFile && File(it, "backend/app/core/config.py").isFile }
            ?: error("the repository root (desktop/package.json) was not found above ${System.getProperty("user.dir")}")
    }

    private fun find(path: String, pattern: Regex): String =
        pattern.find(File(root, path).readText())?.groupValues?.get(1) ?: error("$path: ${pattern.pattern} not found")

    /** "2.9.1": the version of StarkLLM on the computer */
    val version: String by lazy { find("desktop/package.json", Regex("\"version\"\\s*:\\s*\"([^\"]+)\"")) }

    /** "qwen2.5:7b": the model StarkLLM on the computer answers with by default */
    val defaultModel: String by lazy { find("backend/app/core/config.py", Regex("DEFAULT_TEXT_MODEL\"\\s*,\\s*\"([^\"]+)\"")) }
}
