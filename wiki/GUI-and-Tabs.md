# GUI and Tabs

## `helpers/`
- **`app.py` (`MCLauncherGUI`)**: Main Tkinter application window. Sets up the theme, custom window chrome, background canvas, bottom dock, and tab switching (`Profiles`, `News`, `Console`, `Settings`).
- **`theme.py`**: Color palette, fonts, and Tkinter styling constants.
- **`window_chrome.py`**: Custom frameless/titlebar chrome handling across Linux, macOS, and Windows.
- **`background.py`**: Renders and resizes the launcher background image (`background.png` or custom `bg_image`) on window resize.
- **`dock.py`**: Bottom navigation dock with tab buttons, launch/play controls, and progress bar during downloads.
- **`icons.py`**: Loads and caches UI icons and base64/PhotoImage assets from `images/` and `banner.png`.
- **`platform_helper.py`**: OS detection (`IS_WINDOWS`, `IS_MAC`), `default_mc_dir()`, and `open_folder(path)`.
- **`java_helper.py`**: Finds Java (`JAVA_HOME`, `PATH`, Windows `Program Files` vendors, Linux `/usr/lib/jvm`), tests `java -version`, and reads JVM args config.
- **`process_helper.py`**: Manages running the Minecraft subprocess and streaming stdout/stderr to the Console tab.
- **`download_helper.py`**: Threaded file downloading with SHA-1 verification and progress callbacks.

## `helpers/tabs/`
- **`profiles_tab.py`**: Displays installed versions/profiles, lets you select a profile, set username/RAM, and install new vanilla or OptiFine versions.
- **`news_tab.py`**: Fetches and caches Minecraft Java patch notes (`news_cache.json`).
- **`console_tab.py`**: Live log viewer for launcher and game output.
- **`settings_tab.py`**: Configure `.minecraft` directory, Java path, custom JVM arguments, snapshot visibility, and background image.
