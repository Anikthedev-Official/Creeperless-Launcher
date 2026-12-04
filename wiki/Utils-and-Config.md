# Utils and Config

## `utils/configutils/`
- **`launcher_config.json`**: Persisted user settings (`mc_dir`, `username`, `ram_gb`, `jvm_args`, `show_snapshots`, `bg_image`, `java_path`, etc.).
- **`configutil.py`**: `load_launcher_config()` and `save_launcher_config(cfg)` with `DEFAULT_CONFIG` fallbacks.
- **`urlutil.py`**: Centralizes Mojang manifest, resource/asset, OptiFine download, and built-in icon URLs.

## `utils/versionutils/`
- **`get_version.py`**: Fetches the Mojang version manifest and lists available/installed versions.
- **`install_version_util.py`**:
  - Downloads version JSON, client JAR, libraries, OS-specific natives (`OS_NAME`), and asset objects in parallel.
  - Supports OptiFine installation by scraping/downloading from `optifine.net` and running the OptiFine installer via `javac`/`java`.
  - Registers installed versions in `launcher_profiles.json`.

## `utils/LPUtil/`
- **`LauncherProfileUtil.py`**: Reads, creates, and updates `launcher_profiles.json` (`upsert_launcher_profile`, `_default_profiles_data`).

## `utils/getutil/`
- **`getutil.py`**: Helper utilities for fetching remote JSON/files.
