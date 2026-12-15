package de.alexandermora.sethome.config

import com.electronwill.nightconfig.core.CommentedConfig
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test

class SetHomeConfigTest {

    @BeforeEach
    fun load() = ConfigFixture.reset()

    @Test
    fun `defaults keep file storage with five homes`() {
        assertEquals(5, SetHomeConfig.MAX_HOMES_PER_PLAYER.get())
        assertEquals(StorageMode.FILE, SetHomeConfig.STORAGE_MODE.get())
        assertFalse(SetHomeConfig.MIGRATE_FROM_FILE.get())
        assertEquals("sethome.db", SetHomeConfig.SQLITE_FILE_NAME.get())
        assertEquals("mongodb://localhost:27017", SetHomeConfig.MONGODB_URI.get())
        assertEquals("sethome", SetHomeConfig.MONGODB_DATABASE.get())
        assertEquals("homes", SetHomeConfig.MONGODB_COLLECTION.get())
    }

    @Test
    fun `storage modes are the documented three`() {
        assertEquals(listOf("FILE", "MONGODB", "SQLITE"), StorageMode.entries.map { it.name })
    }

    @Test
    fun `out of range max homes is clamped to the nearest bound on load`() {
        mapOf(0 to 1, -3 to 1, 1001 to 1000).forEach { (bad, clamped) ->
            val loaded = CommentedConfig.inMemory().apply { set<Any>("general.maxHomesPerPlayer", bad) }
            SetHomeConfig.SPEC.correct(loaded)
            assertEquals(clamped, loaded.get<Int>("general.maxHomesPerPlayer"), "value $bad")
        }
    }

    @Test
    fun `in range max homes is kept`() {
        listOf(1, 1000).forEach { ok ->
            val loaded = CommentedConfig.inMemory().apply { set<Any>("general.maxHomesPerPlayer", ok) }
            SetHomeConfig.SPEC.correct(loaded)
            assertEquals(ok, loaded.get<Int>("general.maxHomesPerPlayer"))
        }
    }
}
