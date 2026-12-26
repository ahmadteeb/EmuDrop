#!/bin/sh
# Updates the game catalog. Must stay POSIX: TrimUI's stock OS has busybox sh and no bash.
# $INFOSCREEN optionally shows messages.
cd "$(dirname "$0")" || exit 1

REPO="ahmadteeb/EmuDrop"
VERSION_FILE="version.txt"  # line 1: app version, line 2: catalog version
CATALOG="assets/catalog.db"

notify() {
    echo "$1"
    [ -z "$INFOSCREEN" ] || "$INFOSCREEN" -m "$@"
}

fail() {
    rm -f "$CATALOG.new"
    notify "$1"
    exit 1
}

notify "Checking for update for database"
local_version=""
[ ! -s "$CATALOG" ] || local_version=$(sed -n '2p' "$VERSION_FILE" 2>/dev/null | tr -d '[:space:]')
latest_version=$(curl -s -k "https://api.github.com/repos/$REPO/tags" |
    grep -o '"name": "[^"]*' | cut -d '"' -f 4 | grep -e '-db$' | head -n 1 | sed 's/-db$//')
echo "Local version: ${local_version:-none}, latest version: ${latest_version:-unknown}"

[ -n "$latest_version" ] || fail "Could not check for database updates."
if [ "$local_version" = "$latest_version" ]; then
    notify "You are already on the latest version: $latest_version"
    exit 0
fi

notify "Downloading database $latest_version. Please wait, this may take a few moments..."
curl -f -L -k -o "$CATALOG.new" \
    "https://github.com/$REPO/releases/download/$latest_version-db/catalog-$latest_version.db" ||
    fail "Database download failed."
mv "$CATALOG.new" "$CATALOG"
app_version=$(sed -n '1p' "$VERSION_FILE" 2>/dev/null)
printf '%s\n%s\n' "$app_version" "$latest_version" > "$VERSION_FILE"
notify "Database update complete."
