# Core and CLI

## `mc_gui.py`
The GUI entry point. Creates the root `tk.Tk()` window, instantiates `MCLauncherGUI(root)` from `helpers/app.py`, and starts `root.mainloop()`.

## `mc_core.py`
The core backend for listing, installing, and launching Minecraft.

- **Configuration & Constants**:
  - Loads `launcher_config.json` via `utils.configutils.configutil.load_launcher_config()`.
  - Sets `MC_DIR`, `DEFAULT_USER`, and Mojang/OptiFine URLs from `utils.configutils.urlutil`.
  - Detects OS via `helpers.platform_helper` (`IS_WINDOWS`, `IS_MAC`) and sets `OS_NAME` (`"windows"`, `"osx"`, `"linux"`) and `_NATIVE_EXTS` (`.dll`, `.dylib`/`.jnilib`, `.so`).
- **Directory & Version Helpers**:
  - `set_mc_dir(new_dir)`: Updates `MC_DIR` and saves it to `launcher_config.json`.
  - `load_merged_json(ver_id, mc_dir)`: Loads version JSON and merges parent/inherited version JSONs (used for OptiFine/modded profiles).
  - `rule_allows(rules)` / `maven_to_path(coord)`: Evaluates Mojang library OS rules and converts Maven coordinates to file paths.
- **Launching (`launch_game`)**:
  1. Builds the Java classpath (`cp`) from `libraries` and `_client_jar`, joining with `os.pathsep` (`:` on Linux/macOS, `;` on Windows).
  2. Extracts OS-matching native libraries (`_NATIVE_EXTS`) into `versions/<ver_id>/natives`.
  3. Resolves the Java binary using `helpers.java_helper.resolve(...)` (with Linux Java 8/17 fallback paths when present).
  4. Substitutes launch variables (`${auth_player_name}`, `${game_directory}`, `${natives_directory}`, `${classpath}`, etc.) and spawns the game process.

## `mc.sh`
Bash wrapper for Linux/macOS:
- `gui` (default): Runs `python3 mc_gui.py`.
- `list`: Runs `python3 mc_core.py list`.
- `install <version>`: Runs `python3 mc_core.py install <version>`.
- `play <version> [user] [ram]`: Runs `python3 mc_core.py play ...`.
- `optifine <jar>`: Runs `python3 mc_core.py optifine <jar>`.
- `cli`: Interactive terminal prompt for username, version, and RAM.
