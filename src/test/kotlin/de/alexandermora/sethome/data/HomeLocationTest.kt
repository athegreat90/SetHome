package de.alexandermora.sethome.data

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Test

class HomeLocationTest {

    @Test
    fun `modern dimension identifier is kept`() {
        assertEquals("minecraft:overworld", HomeLocation("minecraft:overworld", 1.0, 2.0, 3.0, 0f, 0f).dimension)
    }

    @Test
    fun `legacy ResourceKey forms are normalized to the identifier`() {
        assertEquals("minecraft:the_nether", HomeLocation.normalizeDimension("ResourceKey[minecraft:dimension / minecraft:the_nether]"))
        assertEquals("minecraft:the_end", HomeLocation.normalizeDimension("ResourceKey(minecraft:dimension / minecraft:the_end)"))
    }

    @Test
    fun `dimension is trimmed and null becomes empty`() {
        assertEquals("minecraft:overworld", HomeLocation.normalizeDimension("  minecraft:overworld  "))
        assertEquals("", HomeLocation.normalizeDimension(null))
    }

    @Test
    fun `normalization applies to the stored value and equality`() {
        val legacy = HomeLocation("ResourceKey[minecraft:dimension / minecraft:overworld]", 1.0, 2.0, 3.0, 4f, 5f)
        assertEquals(HomeLocation("minecraft:overworld", 1.0, 2.0, 3.0, 4f, 5f), legacy)
    }

    @Test
    fun `blank dimension is rejected`() {
        assertThrows(IllegalArgumentException::class.java) { HomeLocation("  ", 0.0, 0.0, 0.0, 0f, 0f) }
    }

    @Test
    fun `non finite coordinates and rotation are rejected`() {
        assertThrows(IllegalArgumentException::class.java) { HomeLocation("a:b", Double.NaN, 0.0, 0.0, 0f, 0f) }
        assertThrows(IllegalArgumentException::class.java) { HomeLocation("a:b", 0.0, Double.POSITIVE_INFINITY, 0.0, 0f, 0f) }
        assertThrows(IllegalArgumentException::class.java) { HomeLocation("a:b", 0.0, 0.0, 0.0, Float.NaN, 0f) }
        assertThrows(IllegalArgumentException::class.java) { HomeLocation("a:b", 0.0, 0.0, 0.0, 0f, Float.NEGATIVE_INFINITY) }
    }
}
