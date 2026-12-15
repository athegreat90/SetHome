package de.alexandermora.sethome.data

import de.alexandermora.sethome.config.ConfigFixture
import de.alexandermora.sethome.config.SetHomeConfig
import de.alexandermora.sethome.config.StorageMode
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path
import java.util.UUID

class HomeStorageServiceTest {

    @TempDir
    lateinit var dir: Path

    private val alice = UUID.fromString("00000000-0000-0000-0000-00000000000a")
    private val spot = HomeLocation("minecraft:overworld", 1.0, 64.0, 2.0, 10f, 20f)

    @BeforeEach
    fun load() = ConfigFixture.reset()

    @AfterEach
    fun stop() = HomeStorageService.shutdown()

    @Test
    fun `using the service before initialize fails`() {
        assertThrows(NullPointerException::class.java) { HomeStorageService.getHomes(alice) }
    }

    @Test
    fun `homes beyond the limit are refused but existing names can be refused as duplicates`() {
        SetHomeConfig.MAX_HOMES_PER_PLAYER.set(2)
        HomeStorageService.initialize(dir)
        assertTrue(HomeStorageService.setHome(alice, "a", spot))
        assertTrue(HomeStorageService.setHome(alice, "b", spot))
        assertThrows(IllegalStateException::class.java) { HomeStorageService.setHome(alice, "c", spot) }
        assertFalse(HomeStorageService.setHome(alice, "a", spot))
    }

    @Test
    fun `deleting a home frees a slot`() {
        SetHomeConfig.MAX_HOMES_PER_PLAYER.set(1)
        HomeStorageService.initialize(dir)
        HomeStorageService.setHome(alice, "a", spot)
        assertTrue(HomeStorageService.deleteHome(alice, "a"))
        assertTrue(HomeStorageService.setHome(alice, "b", spot))
        assertEquals(setOf("b"), HomeStorageService.getHomes(alice))
    }

    @Test
    fun `lowering the limit keeps existing homes`() {
        SetHomeConfig.MAX_HOMES_PER_PLAYER.set(3)
        HomeStorageService.initialize(dir)
        listOf("a", "b", "c").forEach { HomeStorageService.setHome(alice, it, spot) }
        SetHomeConfig.MAX_HOMES_PER_PLAYER.set(1)
        assertEquals(setOf("a", "b", "c"), HomeStorageService.getHomes(alice))
        assertThrows(IllegalStateException::class.java) { HomeStorageService.setHome(alice, "d", spot) }
    }

    @Test
    fun `sqlite mode stores homes in the database file`() {
        SetHomeConfig.STORAGE_MODE.set(StorageMode.SQLITE)
        HomeStorageService.initialize(dir)
        HomeStorageService.setHome(alice, "a", spot)
        assertTrue(Files.exists(dir.resolve("sethome.db")))
        assertFalse(Files.exists(dir.resolve("sethome.toml")))
    }

    @Test
    fun `failed backend falls back to the file backend`() {
        SetHomeConfig.STORAGE_MODE.set(StorageMode.SQLITE)
        // A directory where the database file should be makes SQLite fail to open it.
        Files.createDirectory(dir.resolve(SetHomeConfig.SQLITE_FILE_NAME.get()))
        HomeStorageService.initialize(dir)
        assertTrue(HomeStorageService.setHome(alice, "a", spot))
        assertTrue(Files.exists(dir.resolve("sethome.toml")))
    }

    @Test
    fun `migration copies file homes into the selected backend and keeps the file`() {
        HomesFileRepository(dir).apply { load(); setHome(alice, "old", spot) }
        SetHomeConfig.STORAGE_MODE.set(StorageMode.SQLITE)
        SetHomeConfig.MIGRATE_FROM_FILE.set(true)
        HomeStorageService.initialize(dir)
        assertEquals(spot, HomeStorageService.getHome(alice, "old"))
        assertTrue(Files.exists(dir.resolve("sethome.toml")))
    }

    @Test
    fun `shutdown allows re-initialization with persisted data`() {
        HomeStorageService.initialize(dir)
        HomeStorageService.setHome(alice, "a", spot)
        HomeStorageService.shutdown()
        assertNull(runCatching { HomeStorageService.getHome(alice, "a") }.getOrNull())
        HomeStorageService.initialize(dir)
        assertEquals(spot, HomeStorageService.getHome(alice, "a"))
    }
}
