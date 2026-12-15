# SetHome

SetHome is a server-side NeoForge mod that lets players save, teleport to, list, and delete named home
locations. Homes belong to individual players, are stored by player UUID, and persist across server restarts.

Each home remembers its dimension, coordinates, and facing direction. Players can teleport between
dimensions as long as the saved dimension is available on the server. Server owners can configure the
home limit and choose local TOML, SQLite, or MongoDB storage.

## Requirements and installation

The current source targets:

| Component | Version |
| --- | --- |
| Minecraft | 26.1.2 – 26.4 |
| NeoForge | 26.1.2.109 or newer (built against `26.4.0.33-beta`) |
| KotlinLangForge | 2.20.2-k2.5.0-3.1+neoforge or newer compatible release (older releases refuse Minecraft 26.4) |
| Java | 25 |

Minecraft, NeoForge, and mod versions are defined in [gradle.properties](gradle.properties). The compile/run
target is NeoForge `26.4.0.33-beta`, the only 26.4 build published so far (no stable 26.4 exists yet); the minimum loader version remains independent so older supported
Minecraft installations are not excluded by the newer build target.
See `MEMORY.md` for the version-compatibility decisions behind this range, including a runtime compatibility
shim needed for a config-registration API that NeoForge renamed between the loader used for 26.1.2/26.2 and the
one used for 26.3.

The mod's source is Kotlin, so the server also needs
[KotlinLangForge](https://modrinth.com/mod/kotlin-lang-forge) installed alongside SetHome to supply the Kotlin
runtime — SetHome loads via KotlinLangForge's own `klf` language loader (see `neoforge.mods.toml`), which covers
Minecraft 26.1.2 through 26.4 with KotlinLangForge `2.20.2-k2.5.0-3.1+neoforge`.

1. Set up a NeoForge server using the versions above.
2. Install [KotlinLangForge](https://modrinth.com/mod/kotlin-lang-forge) (`2.20.2-k2.5.0-3.1+neoforge`) in the
   server's `mods/` directory alongside SetHome.
3. Obtain the SetHome JAR, or [build it from source](#development).
4. Place the mod JAR in the server's `mods/` directory.
5. Start the server to generate `config/sethome/sethome-common.toml` and initialize home storage.
6. Join the server and save your first home with `/sethome base`.

Players can use the commands without installing SetHome (or KotlinLangForge) on their clients.

## Commands

| Command | Description |
| --- | --- |
| `/sethome <name>` | Save your current location and facing direction under the given name. |
| `/home <name>` | Teleport to one of your saved homes. |
| `/homes` | List your saved home names alphabetically. |
| `/delhome <name>` | Delete one of your saved homes. |

All four commands are available to players without operator permissions and must be run as a player.
Each player manages their own homes.

- Home names are single words without spaces and are normalized to lowercase: `Base` and `base` refer
  to the same home. Names use Minecraft's unquoted-word characters (letters, digits, `_`, `-`, `.`, `+`); other
  characters such as accents are rejected by the command parser with a generic "trailing data" error (unchanged
  from earlier releases, found by the independent QA run).
- Players can save **5 homes by default**. The server owner can change this limit in the configuration.
- An existing name cannot be overwritten. To move a home, delete it with `/delhome <name>`, then run
  `/sethome <name>` at the new location.

Example:

```text
/sethome base
/sethome mine
/homes
/home base
/delhome mine
```

## Screenshots

### Save a home

`/sethome desert` saves your location and facing direction.

![The /sethome desert command and its Home 'desert' saved confirmation in a badlands biome.](img/modrinth/save-home.png)

### List your homes

`/homes` shows your saved locations.

![The /homes command listing the saved homes desert and jungle.](img/modrinth/list-homes.png)

### Return home

`/home desert` teleports you to your saved location.

![Back at the saved desert location with the Teleported to home 'desert' confirmation in chat.](img/modrinth/teleport-home.png)

### Delete a home

`/delhome cave` removes a saved location.

![The /delhome cave command and its Home 'cave' deleted confirmation.](img/modrinth/delete-home.png)

## Configuration

The configuration file is generated at `config/sethome/sethome-common.toml`. Its default settings are:

```toml
[general]
maxHomesPerPlayer = 5

[storage]
storageMode = "FILE"
migrateFromFile = false

[storage.mongodb]
uri = "mongodb://localhost:27017"
database = "sethome"
collection = "homes"

[storage.sqlite]
fileName = "sethome.db"
```

`general.maxHomesPerPlayer` accepts values from **1 to 1000**. The limit applies when creating a new
home; lowering it preserves existing homes.

Stop the server before editing the configuration and start it again afterward. Storage backend,
connection, and migration settings are applied at server startup.

### Storage backends

Set `storage.storageMode` to one of the following values:

| Mode | Storage location | Setup |
| --- | --- | --- |
| `FILE` (default) | `config/sethome/sethome.toml` | Local TOML file, created automatically. |
| `SQLITE` | `config/sethome/sethome.db` by default | Embedded database, created automatically; customize its filename with `storage.sqlite.fileName`. |
| `MONGODB` | The configured MongoDB database and collection | Provide a running MongoDB instance and configure `storage.mongodb.uri`, `database`, and `collection`. |

The MongoDB and SQLite drivers are bundled with the mod. All local paths above are relative to the
server's working directory. Local home data is stored under `config/sethome/`, shared by worlds run
from that directory.

If the selected database backend fails to load at startup, SetHome logs the failure and uses the FILE
backend for that server session. Each backend keeps its own data; use the migration option below to
copy existing file-backed homes into a database.

If the FILE backend's TOML data cannot be parsed, SetHome copies the broken file to
`config/sethome/sethome.toml.broken-<timestamp>`, resets the active file, and starts with an empty home list.

### Migrating from FILE to SQLite or MongoDB

1. Stop the server and keep the existing `config/sethome/sethome.toml` in place.
2. Set `storageMode` to `"SQLITE"` or `"MONGODB"` in the `[storage]` section and configure that backend.
3. Set `migrateFromFile = true` in the same section, then start the server.
4. Check the server log for the migration result. After the import succeeds, stop the server, set
   `migrateFromFile = false`, and start it again to finish the migration.

Migration copies homes from the TOML file into the selected database, skipping homes that already
exist for the same player and name. The source file is retained. While enabled, migration runs on
every startup, so a home deleted from the database can be imported again if it still exists in the
source file. The setting has no effect in FILE mode or when startup falls back to FILE.

## Development

Install JDK **25**, clone this repository, and run the included Gradle wrapper from the repository root.

The wrapper pins Gradle **9.9.4** with its official distribution checksum. Kotlin `2.5.0`'s documented Gradle support
range was not re-checked for 9.9.4, so the Gradle pin rests on local qualification (compilation, 47 unit tests, packaging and a
real 26.4 server and client run), not on an upstream guarantee. Kotlin remains paired with the version bundled by
KotlinLangForge.

On Linux or macOS:

```sh
./gradlew build
```

On Windows PowerShell:

```powershell
.\gradlew.bat build
```

The packaged mod JAR is written to `build/libs/` as `sethome-<version>.jar`.

Useful development commands (use `.\gradlew.bat` instead of `./gradlew` on Windows):

| Command | Purpose |
| --- | --- |
| `./gradlew test` | Run the unit tests and write `build/reports/jacoco/test/jacocoTestReport.xml`. |
| `./gradlew runClientConnect` | Launch a development client that joins a loopback test server (`127.0.0.1:25580`). |
| `./gradlew runServer` | Launch a development dedicated server with the mod loaded. |
| `./gradlew runClient` | Launch a development Minecraft client with the mod loaded. |
| `./gradlew runData` | Generate resources under `src/generated/resources/`. |
| `./gradlew clean` | Remove build outputs. |
| `./gradlew build --refresh-dependencies` | Refresh the dependency cache and rebuild. |

### Local server and client acceptance test

Use a disposable world outside the repository and cloud-synced directories. A successful build does not prove
that Minecraft loads the mod or that player commands work.

1. Install a dedicated NeoForge `26.4.0.33-beta` server using JDK 25. Put the packaged SetHome JAR and
   KotlinLangForge `2.20.2-k2.5.0-3.1+neoforge` in its `mods/` directory.
2. Read and accept the [Minecraft EULA](https://aka.ms/MinecraftEULA) yourself before enabling `eula=true`.
   In `server.properties`, bind `server-ip=127.0.0.1` and use an available port, for example `server-port=25583`.
   Keep query and RCON disabled.
3. Start the server with `run.bat nogui` on Windows. In a second terminal at the project root, run
   `.\gradlew.bat runClient` to launch the NeoForge development client.
4. The development client uses the unauthenticated `Dev` account. Only for this disposable loopback-bound
   server, and only with explicit consent, use `online-mode=false`. Never use that setting for a public server.
   An authenticated normal launcher client can instead join with `online-mode=true`.
5. In Multiplayer, use Direct Connection to `127.0.0.1:25583`. Run `/sethome base`, `/homes`, move away,
   and run `/home base`; verify position and facing are restored.
6. Confirm duplicate names are rejected, names are normalized, and the configured home limit is enforced.
   Use `stop` in the server console, restart the same server, reconnect, and verify `base` still exists.
7. Run `/delhome base`; `/homes` must omit it and `/home base` must report that it does not exist.

The project development client includes the mod and KLF for development. Separately test with an ordinary
matching client without SetHome/KLF to verify server-only installation. Before advertising the complete
compatibility range, repeat packaged-JAR loading and storage checks on every advertised Minecraft version; the
automated scenarios in [docs/qa](docs/qa/AUTONOMOUS_RUNTIME_TESTING.md) do this and
[the compatibility matrix](docs/qa/COMPATIBILITY_MATRIX.md) records what has actually been verified.

### Releases

Every commit on `main` that changes what ships (`src/`, `build.gradle`, `settings.gradle`, `gradle.properties`,
`gradle/`) gets its own GitHub Release, named `MAJOR.MINOR.PATCH`, with `sethome-<version>.jar` and
`sethome-<version>.jar.sha512`. Documentation-only and CI-only commits release nothing. Nothing is published anywhere
else. [.github/workflows/release.yml](.github/workflows/release.yml) runs on every push to `main`, hourly and on demand;
it reconciles `main` against the existing tags and releases, so a canceled or replaced run never loses a commit.

- The version is `mod_version` when that is a new, higher number; otherwise the next patch above every version already
  tagged. Nothing is committed back to `main`.
- A release is published only after the unit tests of that exact commit pass (SonarQube gates the pull request, not the release). All jobs
  run on GitHub-hosted runners. Real-game QA is a manual check you run before merging
  (see [docs/qa](docs/qa/AUTONOMOUS_RUNTIME_TESTING.md)); CI does not run a game.
- Verify a download with `sha512sum --check sethome-<version>.jar.sha512` and
  `gh attestation verify sethome-<version>.jar --repo <owner>/SetHome`.

Details and recovery are in [docs/ci/CONTINUOUS_RELEASES.md](docs/ci/CONTINUOUS_RELEASES.md); the SonarQube setup is in
[docs/ci/SONARQUBE.md](docs/ci/SONARQUBE.md).

### Resources and licensing

- [NeoForge documentation](https://docs.neoforged.net/)
- [NeoForge Discord](https://discord.neoforged.net/)
- The project uses Mojang's official mapping names, which are covered by the
  [Mojang mapping license](https://github.com/NeoForged/NeoForm/blob/main/Mojang.md).
- The mod license is **All Rights Reserved**, as declared in [gradle.properties](gradle.properties).
