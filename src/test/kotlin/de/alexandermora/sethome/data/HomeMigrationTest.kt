package de.alexandermora.sethome.data

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Path
import java.util.UUID

class HomeMigrationTest {

    @TempDir
    lateinit var dir: Path

    private val alice = UUID.fromString("00000000-0000-0000-0000-00000000000a")
    private val bob = UUID.fromString("00000000-0000-0000-0000-00000000000b")
    private val nether = HomeLocation("minecraft:the_nether", 8.0, 70.0, -8.0, 135f, 20f)
    private val overworld = HomeLocation("minecraft:overworld", 1.5, 64.0, 2.5, 0f, 0f)

    private fun source() = HomesFileRepository(dir.resolve("file")).also {
        it.load()
        it.setHome(alice, "base", nether)
        it.setHome(alice, "mine", overworld)
        it.setHome(bob, "base", overworld)
    }

    private fun target() = HomesSqliteRepository(dir.resolve("target.db")).also { it.load() }

    @Test
    fun `every home is copied with its player dimension coordinates and rotation`() {
        val target = target()
        HomeMigration.migrate(source(), target)
        assertEquals(nether, target.getHome(alice, "base"))
        assertEquals(overworld, target.getHome(alice, "mine"))
        assertEquals(overworld, target.getHome(bob, "base"))
        target.close()
    }

    @Test
    fun `existing destination homes are never overwritten`() {
        val target = target()
        target.setHome(alice, "base", overworld)
        HomeMigration.migrate(source(), target)
        assertEquals(overworld, target.getHome(alice, "base"))
        assertEquals(2, target.countHomes(alice))
        target.close()
    }

    @Test
    fun `repeating the migration changes nothing and leaves the source intact`() {
        val source = source()
        val target = target()
        HomeMigration.migrate(source, target)
        HomeMigration.migrate(source, target)
        assertEquals(2, target.countHomes(alice))
        assertEquals(1, target.countHomes(bob))
        assertEquals(2, source.countHomes(alice))
        target.close()
    }
}
