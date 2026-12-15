package de.alexandermora.sethome.command

import com.mojang.brigadier.CommandDispatcher
import com.mojang.brigadier.tree.ArgumentCommandNode
import net.minecraft.commands.CommandSourceStack
import net.minecraft.commands.arguments.SerializableArgument
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class HomeCommandsTest {

    private val dispatcher = CommandDispatcher<CommandSourceStack>().also { HomeCommands.registerOn(it) }

    @Test
    fun `the four commands are registered`() {
        assertEquals(setOf("delhome", "home", "homes", "sethome"), dispatcher.root.children.map { it.name }.toSet())
    }

    @Test
    fun `home name arguments are accepted by the 26_4 command tree`() {
        // Regression: 26.4 throws "Invalid argument type: string()" at server start for plain Brigadier string types.
        for (name in listOf("sethome", "home", "delhome")) {
            val argument = dispatcher.root.getChild(name).children.single() as ArgumentCommandNode<*, *>
            assertEquals("name", argument.name)
            assertTrue(argument.type is SerializableArgument.BrigadierWrapper<*>, "$name uses ${argument.type}")
        }
    }

    @Test
    fun `homes takes no argument and runs`() {
        val homes = dispatcher.root.getChild("homes")
        assertNotNull(homes.command)
        assertTrue(homes.children.isEmpty())
    }
}
