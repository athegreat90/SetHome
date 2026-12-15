package de.alexandermora.sethome.data

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import java.util.UUID

/** Behavior every storage backend must share; each backend's test class supplies a fresh, loaded repository. */
abstract class RepositoryContract {

    protected abstract fun newRepository(): HomesRepository

    protected val alice: UUID = UUID.fromString("00000000-0000-0000-0000-00000000000a")
    protected val bob: UUID = UUID.fromString("00000000-0000-0000-0000-00000000000b")
    protected val spot = HomeLocation("minecraft:overworld", 10.5, 64.0, -3.25, 90f, -12.5f)

    @Test
    fun `saved home is returned with exact coordinates and rotation`() {
        val repo = newRepository()
        assertTrue(repo.setHome(alice, "base", spot))
        assertEquals(spot, repo.getHome(alice, "base"))
        repo.close()
    }

    @Test
    fun `names are case insensitive and trimmed`() {
        val repo = newRepository()
        repo.setHome(alice, "  Base ", spot)
        assertEquals(spot, repo.getHome(alice, "BASE"))
        assertEquals(setOf("base"), repo.getHomes(alice))
        repo.close()
    }

    @Test
    fun `duplicate name is refused without overwriting`() {
        val repo = newRepository()
        val other = HomeLocation("minecraft:the_nether", 1.0, 2.0, 3.0, 0f, 0f)
        assertTrue(repo.setHome(alice, "base", spot))
        assertFalse(repo.setHome(alice, "BASE", other))
        assertEquals(spot, repo.getHome(alice, "base"))
        assertEquals(1, repo.countHomes(alice))
        repo.close()
    }

    @Test
    fun `blank name is rejected`() {
        val repo = newRepository()
        assertThrows(IllegalArgumentException::class.java) { repo.setHome(alice, "   ", spot) }
        repo.close()
    }

    @Test
    fun `homes are listed alphabetically`() {
        val repo = newRepository()
        listOf("zeta", "alpha", "mid").forEach { repo.setHome(alice, it, spot) }
        assertEquals(listOf("alpha", "mid", "zeta"), repo.getHomes(alice).toList())
        repo.close()
    }

    @Test
    fun `players are isolated and may reuse names`() {
        val repo = newRepository()
        val bobSpot = HomeLocation("minecraft:the_end", 0.0, 50.0, 0.0, 0f, 0f)
        repo.setHome(alice, "base", spot)
        repo.setHome(bob, "base", bobSpot)
        assertEquals(spot, repo.getHome(alice, "base"))
        assertEquals(bobSpot, repo.getHome(bob, "base"))
        assertTrue(repo.deleteHome(alice, "base"))
        assertNull(repo.getHome(alice, "base"))
        assertEquals(bobSpot, repo.getHome(bob, "base"))
        repo.close()
    }

    @Test
    fun `delete reports whether something was removed and frees a slot`() {
        val repo = newRepository()
        repo.setHome(alice, "base", spot)
        assertTrue(repo.deleteHome(alice, "Base"))
        assertFalse(repo.deleteHome(alice, "base"))
        assertEquals(0, repo.countHomes(alice))
        assertNull(repo.getHome(alice, "missing"))
        repo.close()
    }
}
