package com.starkllm.app

import org.junit.Assert.assertEquals
import org.junit.Test

class ActionTextTest {
    @Test
    fun `going offline says that the PC accepted it, not that it is offline`() {
        assertEquals(R.string.action_offline_started, actionText("go-offline", ok = true))
    }

    @Test
    fun `a refused go-offline says so`() {
        assertEquals(R.string.action_offline_failed, actionText("go-offline", ok = false))
    }

    @Test
    fun `the backup is unchanged`() {
        assertEquals(R.string.action_backup_done, actionText("backup-now", ok = true))
        assertEquals(R.string.action_backup_failed, actionText("backup-now", ok = false))
    }
}
