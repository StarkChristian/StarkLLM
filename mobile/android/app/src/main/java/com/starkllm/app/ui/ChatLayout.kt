package com.starkllm.app.ui

/**
 * The layout of the chat on this device, apart from the colours (ui/Themes.kt), as on the PC (frontend/src/utils/
 * chatLayout.js). STANDARD is chat page F (owner, 14 Dec 2026: the default on phone and tablet). Paper (answers on a
 * sheet) and Focus (no avatar, the box in the middle of an empty chat) come later as choices under Settings; until then
 * every saved value means STANDARD. Stored per device (AppPrefs.layout), never sent to the PC.
 */
enum class ChatLayout(val id: String) {
    STANDARD("standard");

    companion object {
        val DEFAULT = STANDARD

        fun of(id: String?): ChatLayout = entries.firstOrNull { it.id == id } ?: DEFAULT
    }
}
