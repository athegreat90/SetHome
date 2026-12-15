package de.alexandermora.sethome.config

import com.electronwill.nightconfig.core.CommentedConfig
import net.neoforged.fml.ModContainer
import net.neoforged.fml.config.IConfigSpec
import net.neoforged.fml.config.ModConfig
import org.mockito.Mockito
import java.nio.file.Path
import java.util.concurrent.locks.ReentrantLock

/**
 * Loads the real [SetHomeConfig.SPEC] over an in-memory config so `.get()`/`.set()` work outside a running game.
 * `ILoadedConfig` is sealed and its only implementation and `ModConfig`'s constructor are package-private in
 * FancyModLoader, hence the reflection; the mod container is a mock because saving only notifies it.
 */
object ConfigFixture {

    private val modConfigConstructor = ModConfig::class.java.getDeclaredConstructor(
        ModConfig.Type::class.java, IConfigSpec::class.java, ModContainer::class.java,
        String::class.java, ReentrantLock::class.java
    ).apply { isAccessible = true }

    private val loadedConfigConstructor = Class.forName("net.neoforged.fml.config.LoadedConfig").getDeclaredConstructor(
        CommentedConfig::class.java, Path::class.java, ModConfig::class.java
    ).apply { isAccessible = true }

    fun reset() {
        val modConfig = modConfigConstructor.newInstance(
            ModConfig.Type.valueOf("LOCAL"), SetHomeConfig.SPEC, Mockito.mock(ModContainer::class.java),
            "sethome-test.toml", ReentrantLock()
        ) as ModConfig
        SetHomeConfig.SPEC.acceptConfig(
            loadedConfigConstructor.newInstance(CommentedConfig.inMemory(), null, modConfig) as IConfigSpec.ILoadedConfig
        )
    }
}
