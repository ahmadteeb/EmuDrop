#!/bin/sh
# Updates the app. Must stay POSIX: TrimUI's stock OS has busybox sh and no bash.
# $RELEASE_ASSET is this OS's file in the release. $INFOSCREEN optionally shows messages.
cd "$(dirname "$0")" || exit 1

REPO="ahmadteeb/EmuDrop"
VERSION_FILE="version.txt"  # line 1: app version, line 2: catalog version

notify() {
    echo "$1"
    [ -z "$INFOSCREEN" ] || "$INFOSCREEN" -m "$@"
}

fail() {
    rm -rf "$RELEASE_ASSET" temp_extract
    notify "$1 Keeping the current version."
    exit 1
}

notify "Checking for update for EmuDrop"
local_version=$(sed -n '1p' "$VERSION_FILE" 2>/dev/null | tr -d '[:space:]')
latest_version=$(curl -s -k "https://api.github.com/repos/$REPO/tags" |
    grep -o '"name": "[^"]*' | cut -d '"' -f 4 | grep -v -e '-db$' | head -n 1)
echo "Local version: ${local_version:-none}, latest version: ${latest_version:-unknown}"

[ -n "$latest_version" ] || fail "Could not check for updates."
if [ "$local_version" = "$latest_version" ]; then
    notify "You are already on the latest version: $latest_version"
    exit 0
fi

notify "Updating to $latest_version. Please wait, this may take a few moments..."
rm -rf temp_extract
mkdir temp_extract
curl -f -L -k -o "$RELEASE_ASSET" \
    "https://github.com/$REPO/releases/download/$latest_version/$RELEASE_ASSET" || fail "Download failed."
case "$RELEASE_ASSET" in
    *.zip) unzip -q -o "$RELEASE_ASSET" -d temp_extract ;;
    *) tar -xzf "$RELEASE_ASSET" -C temp_extract ;;
esac || fail "The download is damaged."

# Nothing is deleted before the new version is known to be complete
new_app=$(ls -d temp_extract/*/ 2>/dev/null | head -n 1)
[ -s "${new_app}EmuDrop" ] && [ -s "${new_app}launch.sh" ] || fail "The download is incomplete."

# Keep the downloaded catalog, its version, and the user's RomM login and language
db_version=$(sed -n '2p' "$VERSION_FILE" 2>/dev/null)
for item in assets/catalog.db assets/romm.json assets/language.txt; do
    [ ! -s "$item" ] || mv "$item" "${new_app}assets/" || fail "Could not keep $item."
done
for item in *; do
    case "$item" in
        temp_extract) ;;
        *) rm -rf "$item" ;;
    esac
done
mv "$new_app"* .
rm -rf temp_extract
printf '%s\n%s\n' "$latest_version" "$db_version" > "$VERSION_FILE"
notify "EmuDrop update complete."
