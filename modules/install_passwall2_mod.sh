#!/bin/sh
# Standalone PassWall2 GUI mod installer
# Customized for frenzydrive/openwrt-scripts

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
MAGENTA='\033[0;35m'
NC='\033[0m'

MOD_URL='https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/assets/passwall2/mod.zip'

info() { printf '%b\n' "${GREEN}$*${NC}"; }
warn() { printf '%b\n' "${YELLOW}$*${NC}"; }
die()  { printf '%b\n' "${RED}$*${NC}" >&2; exit 1; }

[ "$(id -u)" = '0' ] || die 'Run this script as root.'
[ -r /etc/openwrt_release ] || die 'OpenWrt required.'
[ -x /etc/init.d/passwall2 ] || die 'PassWall2 is not installed.'

if ! command -v unzip >/dev/null 2>&1; then
    info 'Installing unzip...'

    if command -v apk >/dev/null 2>&1; then
        apk add unzip
    elif command -v opkg >/dev/null 2>&1; then
        opkg update
        opkg install unzip
    else
        die 'Unsupported package manager.'
    fi
fi

TMP_DIR="$(mktemp -d /tmp/passwall2-mod.XXXXXX)"
TMP_MOD="$TMP_DIR/mod.zip"

trap 'rm -rf "$TMP_DIR"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

info 'Downloading PassWall2 GUI mod...'

if ! wget -O "$TMP_MOD" "$MOD_URL"; then
    warn 'wget failed. Trying curl...'

    command -v curl >/dev/null 2>&1 || die 'curl is not installed.'

    curl -4 -fL --connect-timeout 15 \
        --retry 3 -o "$TMP_MOD" "$MOD_URL" || \
        die 'Failed to download mod.zip.'
fi

info 'Validating archive...'

unzip -tq "$TMP_MOD" >/dev/null 2>&1 || \
    die 'Invalid or incomplete ZIP archive.'

info 'Applying PassWall2 GUI mod...'

unzip -o "$TMP_MOD" -d / || die 'Failed to apply GUI mod.'

info 'Clearing LuCI cache...'

rm -rf /tmp/luci-indexcache /tmp/luci-modulecache

printf '%b\n' "${GREEN}** PassWall2 GUI mod installed successfully **${NC}"
printf '%b\n' "${MAGENTA}Customized for frenzydrive/openwrt-scripts${NC}"
printf '%b\n' "${YELLOW}Refresh LuCI using Ctrl+F5.${NC}"

exit 0
