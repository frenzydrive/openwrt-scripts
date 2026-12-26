#!/bin/sh
# Backward-compatible entry point for existing installation links.
set -eu
[ "$#" -eq 0 ] || { echo "Usage: sh install_vpn_switch.sh" >&2; exit 1; }
here=$(dirname "$0")
if [ -f "$here/install_switch_manager.sh" ]; then
    exec sh "$here/install_switch_manager.sh"
fi
work=$(mktemp -d /tmp/switch-manager-wrapper.XXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
url=https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_switch_manager.sh
if command -v wget >/dev/null 2>&1; then
    wget -q -O "$work/install.sh" "$url"
elif command -v uclient-fetch >/dev/null 2>&1; then
    uclient-fetch -q -O "$work/install.sh" "$url"
else
    curl -fLsS --proto '=https' --proto-redir '=https' -o "$work/install.sh" "$url"
fi
sh "$work/install.sh"
