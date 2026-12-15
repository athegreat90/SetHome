package de.alexandermora.sethome.data

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path

class HomesSqliteRepositoryTest : RepositoryContract() {

    @TempDir
    lateinit var dir: Path

    private val db get() = dir.resolve("nested").resolve("sethome.db")

    override fun newRepository(): HomesRepository = HomesSqliteRepository(db).also { it.load() }

    @Test
    fun `load creates the database and its directory`() {
        newRepository().close()
        assertTrue(Files.exists(db))
    }

    @Test
    fun `homes survive reopening the database`() {
        newRepository().apply { setHome(alice, "base", spot); close() }
        val reopened = newRepository()
        assertEquals(spot, reopened.getHome(alice, "base"))
        reopened.close()
    }

    @Test
    fun `close is safe before load and when repeated`() {
        HomesSqliteRepository(db).close()
        newRepository().apply { close(); close() }
    }
}
