# EmuDrop Cross-Compilation & Setup

## Prerequisites

Docker with QEMU binfmt registration for ARM64 emulation.

```bash
# Register QEMU (one-time)
docker run --rm --privileged multiarch/qemu-user-static --reset -p yes
```

## Build a Release

```bash
make -C tools/toolchain release DEVICE="Trimui Smart Pro" TARGET_OS=StockOS
make -C tools/toolchain release DEVICE="Trimui Smart Pro" TARGET_OS=Crossmix
make -C tools/toolchain release DEVICE="TrimUI NextUI" TARGET_OS=NextUI
make -C tools/toolchain release DEVICE=Knulli TARGET_OS=Knulli
make -C tools/toolchain release DEVICE="Powkiddy RGB30" TARGET_OS=ROCKNIX
```

This produces `dist/` with the OS-specific layout. For example, ROCKNIX:

```
dist/
├── EmuDrop.sh           ← ES launcher (sits at ports root)
└── EmuDrop/
    ├── EmuDrop          ← ARM64 PyInstaller binary
    ├── db_ota.sh        ← OTA catalog updater
    ├── icon.png         ← ES icon
    └── assets/
        ├── executables/ ← 7z, chdman, etc.
        ├── fonts/       ← arial.ttf
        ├── images/      ← console icons, default image
        ├── settings.json ← device config (screen res, key mapping)
        └── systems.json ← system mappings
```

## Device Installation

### ROCKNIX (Powkiddy RGB30)

ES scans `/storage/roms/ports/` for `.sh` files at root level only.

```bash
export device=192.168.1.xxx
ssh root@$device rm -rf /storage/roms/ports/EmuDrop*
scp -r dist/* root@$device:/storage/roms/ports/
ssh root@$device 'chmod +x /storage/roms/ports/EmuDrop.sh'
# Restart ES or reboot
```

### Knulli

```bash
export device=192.168.1.xxx
ssh root@$device rm -rf /userdata/roms/pygame/EmuDrop*
scp -r dist/* root@$device:/userdata/roms/pygame/
# Restart ES or reboot
```

### NextUI

```bash
scp -r dist/EmuDrop.pak root@$device:/mnt/SDCARD/Tools/tg5040/
```

### Crossmix / Stock OS (Trimui Smart Pro)

```bash
export device=192.168.1.xxx
ssh root@$device rm -rf /mnt/SDCARD/Apps/EmuDrop*
scp -r dist/* root@$device:/mnt/SDCARD/Apps/EmuDrop/
# Restart ES or reboot
```

## Directory Structure

```
device/<DEVICE>/         ← settings.json (OS name, key mapping) and systems.json (ROM folder names)
os/<TARGET_OS>/          ← what ends up in dist/; its only folder is the app folder
os/shared/               ← app and catalog updaters, copied into every app folder except Knulli's
assets/                  ← copied into the app folder, then overwritten by device/<DEVICE>/
```

## Files

| File | Purpose |
|------|---------|
| `EmuDrop.sh` | Shell launcher (Wayland, OTA, binary exec) |
| `app_ota.sh` | App updater via GitHub releases |
| `db_ota.sh` | Catalog DB updater via GitHub releases |
| `assets/settings.json` | OS config, screen resolution, key mapping |
| `EmuDrop` | ARM64 PyInstaller binary |
