#!/bin/sh
# Install the public LuCI Switch Manager release on supported TR3000 boards.
set -eu
umask 077

RELEASES=https://github.com/frenzydrive/luci-app-switch-manager/releases
PACKAGE=luci-app-switch-manager
LOCK=
HOTPLUG=/etc/hotplug.d/button
BACKUPS=/etc/openwrt-scripts/switch-manager-backups
WORK=
BACKUP=
MIGRATED=0

log() { printf '[switch-manager] %s\n' "$*"; }
die() { printf '[switch-manager][ERROR] %s\n' "$*" >&2; exit 1; }

cleanup() {
    rc=$?
    trap - EXIT HUP INT TERM
    if [ "$MIGRATED" = 0 ] && [ -n "$BACKUP" ]; then
        for file in "$BACKUP"/10-vpn-switch*; do
            [ -e "$file" ] || [ -L "$file" ] || continue
            dst="$HOTPLUG/${file##*/}"
            if [ -e "$dst" ] || [ -L "$dst" ]; then
                log "Cannot restore $dst automatically; preserved in $BACKUP" >&2
                rc=1
            elif ! mv "$file" "$dst"; then
                log "Restore failed; preserved in $BACKUP" >&2
                rc=1
            fi
        done
        rmdir "$BACKUP" 2>/dev/null || :
    fi
    [ -z "$LOCK" ] || rmdir "$LOCK" 2>/dev/null || :
    [ -z "$WORK" ] || rm -rf "$WORK"
    exit "$rc"
}

download() {
    url=$1
    dest=$2
    if command -v curl >/dev/null 2>&1; then
        curl -fLsS --connect-timeout 15 --max-time 180 --proto '=https' --proto-redir '=https' -o "$dest" "$url"
    elif command -v wget >/dev/null 2>&1; then
        wget -q -O "$dest" "$url"
    elif command -v uclient-fetch >/dev/null 2>&1; then
        uclient-fetch -q -O "$dest" "$url"
    else
        die "No HTTPS downloader found"
    fi
}

[ "$#" -eq 0 ] || die "Usage: sh install_switch_manager.sh"
[ "$(id -u)" = 0 ] || die "Run as root"
[ -r /etc/openwrt_release ] || die "OpenWrt required"
# shellcheck disable=SC1091
. /etc/openwrt_release
board=$(cat /tmp/sysinfo/board_name 2>/dev/null || :)
case "$board" in
    cudy,tr3000-v1|cudy,tr3000-v1-ubootmod) ;;
    *) die "Unsupported board: ${board:-unknown}" ;;
esac
[ "${DISTRIB_ARCH:-}" = aarch64_cortex-a53 ] || die "Unsupported architecture: ${DISTRIB_ARCH:-unknown}"
# The release currently builds one package per format/branch. Fail closed
# for other branches until the upstream asset layout identifies them.
case "${DISTRIB_RELEASE:-}" in
    24.10.*) manager=opkg; ext=ipk ;;
    25.12.*) manager=apk; ext=apk ;;
    *) die "Supported firmware branches: 24.10 (IPK) and 25.12 (APK)" ;;
esac
printf '%s\n' "$DISTRIB_RELEASE" | grep -Eq '^(24\.10|25\.12)\.[0-9]+$' ||
    die "Stable OpenWrt release required"
command -v "$manager" >/dev/null 2>&1 || die "Expected package manager: $manager"
command -v sha256sum >/dev/null 2>&1 || die "sha256sum required"
command -v uci >/dev/null 2>&1 || die "uci required"

# Do not touch other button bindings. A dangling symlink is a conflict too.
if [ -e /etc/rc.button/BTN_0 ] || [ -L /etc/rc.button/BTN_0 ]; then
    die "Existing /etc/rc.button/BTN_0; resolve this binding manually"
fi
system_config=$(uci -q show system) || die "Cannot inspect system button bindings"
if printf '%s\n' "$system_config" | grep -qE "\.button='BTN_0'$"; then
    die "Existing UCI BTN_0 binding; resolve it manually"
fi
for file in "$HOTPLUG"/10-vpn-switch*; do
    [ -e "$file" ] || [ -L "$file" ] || continue
    [ -f "$file" ] || [ -L "$file" ] || die "Unexpected legacy entry: $file"
done
if [ -f /etc/config/switch_manager ]; then
    changes=$(uci -q changes switch_manager) || die "Cannot inspect Switch Manager settings"
    [ -z "$changes" ] || die "Apply or revert pending Switch Manager changes first"
fi

WORK=$(mktemp -d /tmp/switch-manager-install.XXXXXX) || die "Cannot create temp directory"
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir /tmp/switch-manager-install.lock 2>/dev/null || die "Another install may be running (check /tmp/switch-manager-install.lock)"
LOCK=/tmp/switch-manager-install.lock
log "Detecting latest stable release for $DISTRIB_RELEASE ($ext)"
download "$RELEASES/latest/download/SHA256SUMS" "$WORK/SHA256SUMS" ||
    die "Cannot download release checksums (check HTTPS connectivity and CA certificates)"

# Parse only expected filenames and valid SHA-256 values, without executing
# release metadata. Exactly one compatible asset must match.
record=$(awk -v ext="$ext" -v arch="$DISTRIB_ARCH" '
    NF == 2 && length($1)==64 && $1 ~ /^[0-9a-fA-F]+$/ {
        name=$2
        sub(/^\*/, "", name)
        if (ext=="apk" && name ~ /^luci-app-switch-manager-[0-9]+\.[0-9]+\.[0-9]+-r[0-9]+\.apk$/) {
            print tolower($1), name
        }
        if (ext=="ipk" && name ~ ("^luci-app-switch-manager_[0-9]+\\.[0-9]+\\.[0-9]+-r[0-9]+_(" arch "|all)\\.ipk$")) {
            print tolower($1), name
        }
    }
' "$WORK/SHA256SUMS") || die "Cannot parse release checksums"
[ -n "$record" ] && [ "$(printf '%s\n' "$record" | wc -l)" -eq 1 ] ||
    die "Expected exactly one compatible $ext asset in SHA256SUMS"
hash=${record%% *}
asset=${record#* }
case "$ext" in
    apk) version=${asset#luci-app-switch-manager-}; version=${version%.apk} ;;
    ipk) version=${asset#luci-app-switch-manager_}; version=${version%%_*} ;;
esac
tag=v${version%-r*}
log "Selected $tag / $asset"
# Fetch by the exact version found in the manifest, not another 'latest'
# redirect that could resolve to a newly published release.
download "$RELEASES/download/$tag/$asset" "$WORK/$asset" || die "Package download failed"
actual=$(sha256sum "$WORK/$asset") || die "Cannot hash package"
[ "${actual%% *}" = "$hash" ] || die "Package checksum mismatch"

# Install required dependencies with the standard package-manager trust
# policy. Only the checksum-verified local APK needs --allow-untrusted.
"$manager" update || die "Package index update failed"
case "$manager" in
    apk)
        apk add luci-base rpcd-mod-file jsonfilter || die "Dependency installation failed"
        apk add --allow-untrusted "$WORK/$asset" || die "Package installation failed"
        ;;
    opkg)
        opkg install luci-base rpcd-mod-file jsonfilter || die "Dependency installation failed"
        opkg install "$WORK/$asset" || die "Package installation failed"
        ;;
esac
[ -x /usr/libexec/switch-manager-inventory ] &&
[ -x /etc/init.d/switch-manager ] &&
[ -f /etc/config/switch_manager ] || die "Switch Manager files missing after installation"

# The old scripts stay in place until the new package is installed. While
# they exist, Switch Manager detects the conflict and will not run actions.
# Move all old copies (including .bak.*) outside hotplug, retaining metadata.
# On an ordinary migration failure, restore already moved entries.
for file in "$HOTPLUG"/10-vpn-switch*; do
    [ -e "$file" ] || [ -L "$file" ] || continue
    [ -f "$file" ] || [ -L "$file" ] || die "Unexpected legacy entry: $file"
    if [ -z "$BACKUP" ]; then
        mkdir -p "$BACKUPS" || die "Cannot create backup directory"
        BACKUP=$(mktemp -d "$BACKUPS/migration.XXXXXX") || die "Cannot create migration backup"
        log "Legacy backup: $BACKUP"
    fi
    mv "$file" "$BACKUP/" || die "Cannot archive $file"
done
inventory=$(/usr/libexec/switch-manager-inventory) || die "Cannot inspect installed targets"
if printf '%s\n' "$inventory" | grep -qx conflict; then
    die "Other BTN_0 handler detected; inspect the configuration"
fi
MIGRATED=1
[ -z "$BACKUP" ] || log "Old handler(s) preserved in $BACKUP"
rm -f /tmp/luci-indexcache* 2>/dev/null || :
rm -rf /tmp/luci-modulecache 2>/dev/null || :
# Reload RPC permissions; no network, VPN, LED or switch action is invoked.
if [ -x /etc/init.d/rpcd ]; then
    /etc/init.d/rpcd restart || log "RPC reload failed; restart rpcd manually"
fi
log "Installed $PACKAGE $version"
log "Open LuCI > System > Switch Manager. Review the binding before moving the switch."
log "Existing UCI settings are preserved. Fresh installs use monitor mode."
