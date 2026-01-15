# Steam Lua Generator

A modern, user-friendly desktop application for generating Lua scripts for Steam games. This tool automatically fetches decryption keys from the luckygametools repository and creates properly formatted Lua files compatible with DepotDownloader.

## Features

- **Modern Dark UI**: Clean, premium interface with smooth animations and responsive design.
- **Smart Search**: Search for games by name with instant dropdown suggestions.
- **Flexible Output**: Choose between using game names or App IDs for Lua filenames.
- **Custom Save Location**: Browse and select where to save generated Lua files.
- **Portable**: Standalone executable, no installation required.
- **Fast & Reliable**: Optimized for quick key retrieval and script generation.

## Usage

1. Download the `steam_lua_generator.exe` file.
2. Run the executable to launch the application.
3. **Enter Game Details**:
   - Type a game name in the search bar for suggestions, or enter an App ID directly.
   - Select from the dropdown suggestions if available.
4. **Configure Output**:
   - Choose whether to name the Lua file after the game or use the App ID.
   - Click "Browse" to select a save directory.
5. **Generate**: Click the "Generate" button to create the Lua script.
6. The file will be saved to your chosen location with a success message.

## Example Output

For a game with App ID 1817070, the generated Lua file contains:

```
addappid(1817070)
addappid(1817071,0,"490a357029d1621deff9708e5d42f19324ccc758124ae1b455e091551df2a041")
addappid(1817072,0,"ae2589c0e9de7a18dea92ceac08a6537cf7b83c1983e9f4738a188a49fd137f9")
...
```

## Requirements

- Windows 10/11
- Internet connection for key fetching and game suggestions
- No additional dependencies (bundled in executable)

## How It Works

The application securely retrieves encrypted app information from the luckygametools/steam-cfg public repository, decrypts it using industry-standard AES and XOR methods, and parses the data to extract depot keys. It then generates a properly formatted Lua script for use with DepotDownloader.

## Building from Source

1. Install Python 3.13+
2. Install dependencies: `pip install PySide6 httpx ujson pycryptodome aiofiles requests`
3. Include the `pygob` module
4. Run `pyinstaller steam_lua_generator.spec`

## Credits

- Keys sourced from [luckygametools/steam-cfg](https://github.com/luckygametools/steam-cfg)
- Developed by Araf