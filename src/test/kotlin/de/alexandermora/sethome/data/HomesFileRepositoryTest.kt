package de.alexandermora.sethome.data

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path
import kotlin.io.path.listDirectoryEntries
import kotlin.io.path.readText
import kotlin.io.path.writeText

class HomesFileRepositoryTest : RepositoryContract() {

    @TempDir
    lateinit var dir: Path

    override fun newRepository(): HomesRepository = HomesFileRepository(dir).also { it.load() }

    private val file get() = dir.resolve("sethome.toml")

    @Test
    fun `load creates the data file`() {
        newRepository()
        assertTrue(Files.exists(file))
    }

    @Test
    fun `homes survive a restart`() {
        newRepository().setHome(alice, "base", spot)
        assertEquals(spot, newRepository().getHome(alice, "base"))
    }

    @Test
    fun `malformed file is backed up and reset without crashing`() {
        file.writeText("this = is [not valid toml")
        val repo = newRepository()
        assertEquals(0, repo.countHomes(alice))
        assertEquals(1, dir.listDirectoryEntries("sethome.toml.broken-*").size)
        assertTrue(file.readText().startsWith("# SetHome persistent data file"))
    }

    @Test
    fun `invalid uuid and malformed homes are skipped while valid ones load`() {
        file.writeText(
            """
            [players."not-a-uuid".base]
            dimension = "minecraft:overworld"
            x = 1.0
            y = 2.0
            z = 3.0
            yaw = 0.0
            pitch = 0.0

            [players."$alice".good]
            dimension = "minecraft:overworld"
            x = 1.0
            y = 2.0
            z = 3.0
            yaw = 4.0
            pitch = 5.0

            [players."$alice".bad]
            dimension = "minecraft:overworld"
            x = 1.0
            """.trimIndent()
        )
        val repo = newRepository()
        assertEquals(setOf("good"), repo.getHomes(alice))
        assertEquals(HomeLocation("minecraft:overworld", 1.0, 2.0, 3.0, 4f, 5f), repo.getHome(alice, "good"))
    }

    @Test
    fun `legacy dimension strings are normalized on load`() {
        file.writeText(
            """
            [players."$alice".old]
            dimension = "ResourceKey[minecraft:dimension / minecraft:the_nether]"
            x = 1.0
            y = 2.0
            z = 3.0
            yaw = 0.0
            pitch = 0.0
            """.trimIndent()
        )
        assertEquals("minecraft:the_nether", (newRepository().getHome(alice, "old"))!!.dimension)
        assertNull(newRepository().getHome(bob, "old"))
    }
}
