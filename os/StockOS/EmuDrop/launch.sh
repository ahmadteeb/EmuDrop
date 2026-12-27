#!/bin/sh
# Must stay /bin/sh: the stock OS has no bash, and the app menu fails silently without it
APP_DIR=$(cd "$(dirname "$0")" && pwd)
cd "$APP_DIR" || exit 1

chmod -R 777 .

# The SDL2 libraries moved between firmware versions
for PYSDL2_DLL_PATH in /usr/trimui/lib /usr/lib; do
    [ -e "$PYSDL2_DLL_PATH/libSDL2_ttf-2.0.so.0" ] && break
done
export PYSDL2_DLL_PATH
export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:/mnt/SDCARD/System/lib/

if ping -c 1 8.8.8.8 > /dev/null 2>&1; then
    export RELEASE_ASSET="EmuDropStockOS.tar.gz"
    sh app_ota.sh
    sh db_ota.sh
else
    echo "No internet connection, skipping updates."
fi

echo performance >/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
echo 1608000 >/sys/devices/system/cpu/cpu0/cpufreq/scaling_min_freq
echo 1 > /tmp/stay_awake #keep screen awake

export ROMS_DIR="/mnt/SDCARD/Roms/"
export IMGS_DIR="/mnt/SDCARD/Imgs/{SYSTEM}/{IMAGE_NAME}.png"
export EXECUTABLES_DIR="$APP_DIR/assets/executables/"
export PORTMASTER_DIR="/mnt/SDCARD/Apps/PortMaster/PortMaster"
export PORTS_DIR="/mnt/SDCARD/Data/ports"

./EmuDrop
rm /tmp/stay_awake
