# EmuDrop

**[Visit the EmuDrop website](https://ahmadteeb.github.io/EmuDrop/)** to find the right download for your handheld and see how to install it.

A modern, user-friendly game ROM downloader application mainly for Trimui Smart Pro and Trimui Brick developed using Python and SDL2. This application provides a sleek interface for browsing and downloading retro game ROMs with a controller-friendly design.

## ☕ Support Me
If you like this project, consider supporting me:

<p align="center">
  <a href="https://www.buymeacoffee.com/ahmadteeb"><img src="https://img.buymeacoffee.com/button-api/?text=Support%20Me&emoji=&slug=ahmadteeb&button_colour=7C3AED&font_colour=ffffff&font_family=Inter&outline_colour=ffffff&coffee_colour=FFDD00" alt="Support Me"></a>
</p>

## 🎮 Devices Support

<div align="center">

<table>
  <thead>
    <tr>
      <th>Device Name</th>
      <th>OS</th>
    </tr>
  </thead>
  <tbody align="center">
    <tr><td>TrimUI Smart Pro</td><td><code>Stock</code> <code>Crossmix</code> <code>Knulli</code> <code>NextUI</code></td></tr>
    <tr><td>TrimUI Smart Pro S</td><td><code>Stock</code></td></tr>
    <tr><td>TrimUI Brick</td><td><code>Stock</code> <code>Crossmix</code> <code>Knulli</code> <code>NextUI</code></td></tr>
    <tr><td>RG35XX Original</td><td><code>Knulli</code></td></tr>
    <tr><td>RG35XX 2024</td><td><code>Knulli</code></td></tr>
    <tr><td>RG35XX Plus</td><td><code>Knulli</code></td></tr>
    <tr><td>RG35XX SP</td><td><code>Knulli</code></td></tr>
    <tr><td>RG35XX-H</td><td><code>Knulli</code></td></tr>
    <tr><td>RG35XX-V</td><td><code>Knulli</code></td></tr>
    <tr><td>RG-CubeXX</td><td><code>Knulli</code></td></tr>
    <tr><td>Powkiddy RGB30</td><td><code>ROCKNIX</code></td></tr>
  </tbody>
</table>

</div>


## 📸 Screenshots

<div align="center">

### 🎮 Platform Selection
![Platforms View](screenshots/platforms.png)
*Browse through a curated collection of gaming platforms. The intuitive interface makes it easy to navigate between different systems.*

### 🎯 Game Selection
![Games View](screenshots/games.png)
*Explore an extensive library of games for your chosen platform. Each game entry includes detailed information and cover art.*

### 🔍 Search & Discovery
![Search Interface](screenshots/search.png)
*Powerful search functionality with instant results. Find your favorite games quickly with our optimized search engine.*

### 📚 Source Selection
![Sources View](screenshots/sources.png)
*Filter and discover games from various trusted sources. Easily switch between different ROM providers, each offering unique collections and regional variants. Our intelligent source filtering helps you find the perfect version of your favorite games.*

### ⬇️ Download Center
![Downloads View](screenshots/downloads.png)
*Monitor and manage your downloads with real-time progress tracking. Queue multiple downloads and track their status.*

</div>

## Features

- 🎮 Controller Support: Full gamepad support for easy navigation
- ⌨️ On-screen Keyboard: Virtual keyboard for search functionality
- 📱 Modern UI: Clean and intuitive interface built with SDL2
- 🗂️ platform Management: Browse games by platform/platform
- ⬇️ Download Management: Track and manage game downloads
- 🖼️ Rom Imgs Scrapping: Downloading the game 2d art box cover
- 🔍 Search Functionality: Find games quickly
- 📺 Game Preview: View game information and images
- 🎯 Progress Tracking: Visual feedback for downloads
- 💾 Multi-format Support: Handles various ROM formats and compression
- 🔄 Auto Updates: Built-in OTA updates for seamless app maintenance
- 📚 Sources: Game ROMs from different sources
- 🔒 Download Queue: Manage multiple downloads simultaneously
- 🗑️ Cache Management: Automatic cleanup of temporary files
- 📱 Responsive Design: Adapts to different screen sizes
- 🗄️ SQLite Database: Efficient data storage and retrieval
- 📊 Data Analytics: Enhanced search and filtering capabilities
- 🔄 Data Synchronization: Real-time updates and consistency
- 📈 Performance Optimization: Faster data access and queries

## Bugs Solved

- Fixed screen timeout issue when device is left idle
- Fixed memory leaks in SDL2 texture handling
- Resolved controller input lag issues
- Fixed download progress bar accuracy
- Corrected platform detection on Trimui Smart Pro
- Resolved screen tearing during scrolling
- Fixed keyboard input handling on special characters
- Corrected download queue management
- Resolved image caching issues
- Corrected search functionality with special characters
- Resolved download resume functionality
- Fixed screen orientation issues
- Corrected touch input calibration
- Resolved memory management during large downloads
- Fixed UI scaling on different resolutions
- Optimized JSON to SQLite migration process
- Fixed data consistency issues during updates
- Resolved database indexing performance
- Corrected data synchronization conflicts
- Fixed query optimization for large datasets

## Installation
Download the file for your OS from the [latest release](https://github.com/ahmadteeb/EmuDrop/releases/latest) and extract it to the folder below.

| OS | File | Extract to |
|---|---|---|
| Stock OS | `EmuDropStockOS.tar.gz` | `/mnt/SDCARD/Apps/` |
| CrossMix | `EmuDrop.zip` | `/mnt/SDCARD/Apps/` |
| NextUI | `EmuDropNextUI.zip` | `/mnt/SDCARD/Tools/tg5040/` |
| Knulli | `EmuDropKnulli.zip` | `/userdata/roms/pygame/` |
| ROCKNIX | `EmuDropROCKNIX.zip` | `/storage/roms/ports/` |

On Knulli, run EmuDropKeyConfig from the pygame menu to change the key mapping.

## Language
EmuDrop uses the language your device is set to. To pick another one, press SELECT on the platforms screen.

Available: Arabic, Chinese (Simplified and Traditional), Czech, Dutch, English, French, German, Greek, Hungarian, Indonesian, Italian, Japanese, Korean, Polish, Portuguese, Portuguese (Brazil), Romanian, Russian, Spanish, Swedish, Turkish, Ukrainian and Vietnamese.

To add or correct a language, edit the files in `assets/lang/`. Each one maps the English text to its translation. After changing Chinese, Japanese or Korean, also run `tools/build_cjk_fonts.py`.

## PortMaster
If [PortMaster](https://portmaster.games) is installed, its ports appear as a platform next to All Platforms. EmuDrop downloads and installs the port together with the runtime it needs, so you do not have to open PortMaster for each game. The ports use its files to run, so keep it on the device, and open it once after installing it so it can set itself up.

Press SELECT in the list to show only ports that are ready to play. The others need files from a copy of the game you own.

This works on Stock OS, CrossMix, Knulli and ROCKNIX. It is not available on NextUI, which has its own version of PortMaster. Ports that only run on 32-bit systems are not listed.

## RomM
To browse your own [RomM](https://github.com/rommapp/romm) server, create `romm.json` in EmuDrop's `assets` folder:

```json
{
    "url": "http://192.168.1.10:8080",
    "username": "me",
    "password": "secret"
}
```

Then press START on the platforms screen to switch between the catalog and RomM. The password is stored as plain text, so use an account that can only read.

## Requirements

- Python 3.6+
- SDL2 and its dependencies
- Required Python packages (listed in requirements.txt)

## Cross-Compiling

```bash
# Prerequisite: Register QEMU (one-time)
docker run --rm --privileged multiarch/qemu-user-static --reset -p yes

# Build a release for your device/OS
make -C tools/toolchain release DEVICE="Trimui Smart Pro" TARGET_OS=StockOS
make -C tools/toolchain release DEVICE="Trimui Smart Pro" TARGET_OS=Crossmix
make -C tools/toolchain release DEVICE="TrimUI NextUI" TARGET_OS=NextUI
make -C tools/toolchain release DEVICE=Knulli TARGET_OS=Knulli
make -C tools/toolchain release DEVICE="Powkiddy RGB30" TARGET_OS=ROCKNIX

# See SETUP.md for device installation instructions.
```

## Releasing

GitHub Actions builds every OS and publishes them together. Open **Actions > Release > Run workflow** and enter the new version, for example `v2.2.0`. The tag is created with the finished release.

Pushing a `v1.2.3` tag also works, but versions up to v2.1.6 delete the app if they check for updates while a tag has no files yet.

## Testing

Run the tests with `python -m unittest discover -s tests`.

1. Start the application:
```bash
cp .env.example .env   # first time only: the folders EmuDrop uses on your PC
python main.py
```

2. Navigation:
   - Use arrow keys or controller D-pad to navigate menus
   - Press A to select
   - Press B to return to previous menu
   - Press Y to show on-screen keyboard for search
   - Press X to show the downloads status
   - Press L/R for page navigation
   - Press SELECT in the games list to choose a source
   - Press SELECT on the platforms screen to choose a language
   - Press A or START to pause or resume the selected download, or X to stop it

3. Downloading Games:
   - Browse platforms or search for specific games
   - Select a game to view details
   - Confirm download when prompted
   - Monitor download progress in the downloads view

## Project Structure

- `app.py`: Main application class and core functionality
- `main.py`: Application entry point
- `ui/`: User interface components
- `utils/`: Utility functions and helpers
- `data/`: Data management and storage
- `device/`: Hardware-specific config (screen res, key mapping per device)
- `os/`: OS-specific launchers, scripts, and structure
- `tools/toolchain`: Cross-compilation toolchain using Docker
- `tools/roms scrapper`: Scrapping the Game Roms links form https://www.consoleroms.com.
- `assets/`: Images, fonts, and other resources

## Development

The application is built using:
- PySDL2 for graphics and input handling
- Custom UI components for a controller-friendly interface
- Asynchronous download management
- Efficient resource management with texture caching
- Modular architecture for easy maintenance

## Logging

The application maintains two log files:
- `EmuDrop.log`: General application logs

## Contributing
Contributions are welcome! Please feel free to submit pull requests.

## Acknowledgments

- SDL2 and PySDL2 teams
- Contributors and maintainers
