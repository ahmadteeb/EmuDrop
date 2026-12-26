#!/bin/sh
APP_DIR=$(cd "$(dirname "$0")" && pwd)
cd "$APP_DIR" || exit 1

chmod -R 777 .

# The SDL2 libraries moved between firmware versions
for PYSDL2_DLL_PATH in /usr/trimui/lib /usr/lib; do
    [ -e "$PYSDL2_DLL_PATH/libSDL2_ttf-2.0.so.0" ] && break
done
export PYSDL2_DLL_PATH

if ping -c 1 8.8.8.8 > /dev/null 2>&1; then
    export RELEASE_ASSET="EmuDropNextUI.zip"
    sh app_ota.sh
    sh db_ota.sh
else
    echo "No internet connection, skipping updates."
fi

export ROMS_DIR="/mnt/SDCARD/Roms/"
export IMGS_DIR="/mnt/SDCARD/Roms/{SYSTEM}/.media/{IMAGE_NAME}.png"
export EXECUTABLES_DIR="$APP_DIR/assets/executables/"

./EmuDrop
