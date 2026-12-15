# Migrating to Minecraft 26.4 (SetHome 3.1.0)

- **Loader:** NeoForge 26.4 has only a beta build so far (`26.4.0.33-beta`); that is what the jar is built and tested
  against. Declared range: Minecraft `[26.1.2,26.5)`, NeoForge `[26.1.2.109,)`.
- **KotlinLangForge:** install `2.20.2-k2.5.0-3.1+neoforge` or newer. 2.14.x/2.15.x refuse Minecraft 26.4.
- **Java:** still 25.
- **Data:** no change. FILE (`config/sethome/sethome.toml`), SQLite and MongoDB formats, the config path
  `config/sethome/sethome-common.toml` and all four commands are unchanged; existing homes keep working.
- **Code change that mattered:** Minecraft 26.4 only accepts its own serializable argument types in the command tree.
  Brigadier's `StringArgumentType` made the server abort with `Invalid argument type: string()`; the home name argument
  now uses `net.minecraft.commands.arguments.StringArgument` when it exists (found by booting the packaged jar, pinned by
  `HomeCommandsTest`).
- **Roll back:** keep the previous jar (3.0.2) and a KotlinLangForge that supports your Minecraft version; the stored data
  is compatible in both directions.
- **Build/tooling:** Gradle 9.9.4, Kotlin 2.5.0, ModDevGradle 2.0.150, MongoDB driver 5.17.0, sqlite-jdbc 3.55.0.0.
  Modrinth publishing was removed; see [CONTINUOUS_RELEASES](ci/CONTINUOUS_RELEASES.md).
