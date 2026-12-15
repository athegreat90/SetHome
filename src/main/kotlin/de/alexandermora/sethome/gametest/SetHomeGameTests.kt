package de.alexandermora.sethome.gametest

import de.alexandermora.sethome.SetHomeMod
import de.alexandermora.sethome.data.HomeStorageService
import net.minecraft.core.registries.Registries
import net.minecraft.gametest.framework.FunctionGameTestInstance
import net.minecraft.gametest.framework.GameTestHelper
import net.minecraft.gametest.framework.TestData
import net.minecraft.gametest.framework.TestEnvironmentDefinition
import net.minecraft.resources.Identifier
import net.minecraft.resources.ResourceKey
import net.minecraft.server.level.ServerPlayer
import net.neoforged.neoforge.event.RegisterGameTestsEvent
import net.neoforged.neoforge.registries.RegisterEvent
import java.util.function.Consumer

/**
 * In-server tests of the real command tree against the real storage service, with a mock player.
 * Registered only when NeoForge enables the `sethome` GameTest namespace (`./gradlew runGameTestServer`).
 */
internal object SetHomeGameTests {
    private val SAVE_AND_DELETE = Identifier.fromNamespaceAndPath(SetHomeMod.MOD_ID, "save_and_delete")
    private val DUPLICATE_AND_CASE = Identifier.fromNamespaceAndPath(SetHomeMod.MOD_ID, "duplicate_and_case")
    private val functions: Map<Identifier, Consumer<GameTestHelper>> = mapOf(
        SAVE_AND_DELETE to Consumer(::saveAndDelete),
        DUPLICATE_AND_CASE to Consumer(::duplicateAndCase)
    )

    fun registerFunctions(event: RegisterEvent) {
        event.register(Registries.TEST_FUNCTION) { registry -> functions.forEach { (id, fn) -> registry.register(id, fn) } }
    }

    fun registerTests(event: RegisterGameTestsEvent) {
        val environment = event.registerEnvironment(
            Identifier.fromNamespaceAndPath(SetHomeMod.MOD_ID, "plain"),
            TestEnvironmentDefinition.AllOf()
        )
        val data = TestData(environment, Identifier.withDefaultNamespace("empty"), 100, 0, true)
        functions.keys.forEach { id ->
            event.registerTest(id, FunctionGameTestInstance(ResourceKey.create(Registries.TEST_FUNCTION, id), data))
        }
    }

    /** Runs the command as the player; failures are reported to the player, so tests assert on stored state. */
    private fun run(helper: GameTestHelper, player: ServerPlayer, command: String) =
        helper.level.server.commands.performPrefixedCommand(player.createCommandSourceStack(), command)

    private fun saveAndDelete(helper: GameTestHelper) {
        val player = helper.makeMockServerPlayerInLevel()
        val id = player.getUUID()
        run(helper, player, "sethome gt_base")
        helper.assertTrue(HomeStorageService.getHome(id, "gt_base") != null, "home was not stored")
        run(helper, player, "delhome gt_base")
        helper.assertTrue(HomeStorageService.getHome(id, "gt_base") == null, "home was not deleted")
        helper.succeed()
    }

    private fun duplicateAndCase(helper: GameTestHelper) {
        val player = helper.makeMockServerPlayerInLevel()
        val id = player.getUUID()
        run(helper, player, "sethome GT_Case")
        helper.assertTrue(HomeStorageService.getHomes(id) == setOf("gt_case"), "name was not normalized: ${HomeStorageService.getHomes(id)}")
        run(helper, player, "sethome gt_case")
        helper.assertTrue(HomeStorageService.getHomes(id).size == 1, "duplicate was stored")
        HomeStorageService.deleteHome(id, "gt_case")
        helper.succeed()
    }
}
