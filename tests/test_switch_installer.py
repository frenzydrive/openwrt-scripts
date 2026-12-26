"""Offline regression tests. All writes and package commands are simulated."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
APK = "luci-app-switch-manager-0.2.0-r1.apk"
IPK = "luci-app-switch-manager_0.2.0-r1_aarch64_cortex-a53.ipk"
RELEASES = "https://github.com/frenzydrive/luci-app-switch-manager/releases"

# These filenames are from the actual v0.2.0 release. Payloads are intentionally
# fake so tests cannot accidentally install real packages.
PAYLOAD = {APK: b"mock apk bytes", IPK: b"mock ipk bytes"}


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bin = self.root / "bin"
        for path in ["bin", "tmp/sysinfo", "etc/hotplug.d/button", "etc/config",
                     "etc/init.d", "etc/rc.button", "usr/libexec", "fixtures", "modules"]:
            (self.root / path).mkdir(parents=True, exist_ok=True)
        self.hotplug = self.root / "etc/hotplug.d/button"
        self.cfg = self.root / "etc/config/switch_manager"
        self.log = self.root / "calls"
        self.log.touch()
        self.board("cudy,tr3000-v1-ubootmod")
        self.firmware("25.12.7")
        for name, payload in PAYLOAD.items():
            (self.root / "fixtures" / name).write_bytes(payload)
        self.manifest()
        self.env = dict(os.environ, PATH=str(self.bin) + ":/usr/bin:/bin",
                        TESTROOT=str(self.root), TESTLOG=str(self.log))
        # Rewrite absolute system paths in the actual script to the fixture root.
        for name in ["install_switch_manager.sh", "install_vpn_switch.sh", "install_all.sh"]:
            source = (REPO / "modules" / name).read_text()
            source = re.sub(r'(?<![A-Za-z0-9_])/(etc|tmp|usr/libexec|sbin)(?=/)',
                            lambda m: str(self.root) + m[0], source)
            (self.root / "modules" / name).write_text(source)
        self.script("bin/id", "echo 0")
        self.script("bin/uci", """
echo "uci $*" >> "$TESTLOG"
case "$*" in
    '-q show system') printf '%s\n' "${SYSTEM_CONFIG:-system.cfg=system}" ;;
    '-q changes switch_manager') printf '%s' "${PENDING:-}" ;;
    *) exit 30 ;;
esac
""")
        # Downloader never contacts the network; only the real release URL
        # and expected exact filenames are accepted.
        self.script("bin/curl", """
echo "curl $*" >> "$TESTLOG"
while [ "$#" -gt 2 ]; do shift; done
dest=$1
url=$2
case "$url" in
    https://github.com/frenzydrive/luci-app-switch-manager/releases/latest/download/SHA256SUMS)
        [ "${FAIL_DOWNLOAD:-}" != manifest ] || exit 1
        cp "$TESTROOT/fixtures/SHA256SUMS" "$dest" ;;
    https://github.com/frenzydrive/luci-app-switch-manager/releases/download/v*/luci-app-switch-manager*)
        [ "${FAIL_DOWNLOAD:-}" != package ] || exit 1
        cp "$TESTROOT/fixtures/${url##*/}" "$dest" ;;
    *) exit 2 ;;
esac
""")
        # Mock package side-effects including preservation of conffiles.
        for command in ["apk", "opkg"]:
            self.script("bin/" + command, """
echo "${0##*/} $*" >> "$TESTLOG"
if [ "$1" = update ]; then
    [ "${FAIL_UPDATE:-0}" = 0 ]
    exit
fi
case "$*" in
    *luci-base*) [ "${FAIL_DEPS:-0}" = 0 ]; exit ;;
    *luci-app-switch-manager*.apk|*luci-app-switch-manager*.ipk)
        [ "${FAIL_INSTALL:-0}" = 0 ] || exit 1
        [ -f "$TESTROOT/etc/config/switch_manager" ] ||
            printf "config switch 'main'\n option enabled '0'\n" > "$TESTROOT/etc/config/switch_manager"
        chmod +x "$TESTROOT/usr/libexec/switch-manager-inventory" "$TESTROOT/etc/init.d/switch-manager"
        exit 0 ;;
    *) exit 40 ;;
esac
""")
        self.script("usr/libexec/switch-manager-inventory", """
if [ "${INVENTORY_FAIL:-0}" = 1 ]; then exit 1; fi
if [ "${INVENTORY_CONFLICT:-0}" = 1 ]; then echo conflict; fi
for f in "$TESTROOT"/etc/hotplug.d/button/10-vpn-switch*; do
    [ ! -e "$f" ] || echo conflict
done
""", executable=False)
        self.script("etc/init.d/switch-manager", "exit 51", executable=False)
        self.script("etc/init.d/rpcd", 'echo "rpcd $*" >> "$TESTLOG"')

    def script(self, path, body, executable=True):
        p = self.root / path
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(0o755 if executable else 0o644)

    def board(self, board):
        (self.root / "tmp/sysinfo/board_name").write_text(board + "\n")

    def firmware(self, version, arch="aarch64_cortex-a53"):
        (self.root / "etc/openwrt_release").write_text(
            f"DISTRIB_RELEASE='{version}'\nDISTRIB_ARCH='{arch}'\n"
            "DISTRIB_TARGET='mediatek/filogic'\n")

    def manifest(self, payloads=None, extra=""):
        payloads = PAYLOAD if payloads is None else payloads
        (self.root / "fixtures/SHA256SUMS").write_text(
            "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n,b in payloads.items()) + extra)

    def legacy(self, name="10-vpn-switch"):
        file = self.hotplug / name
        file.write_text("# original handler\n")
        file.chmod(0o751)
        return file

    def execute(self, *args, name="install_switch_manager.sh", ok=True, **env):
        run = subprocess.run(["sh", str(self.root / "modules" / name), *args],
                             env=dict(self.env, **env), text=True, capture_output=True, timeout=10)
        self.assertEqual(run.returncode == 0, ok, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def calls(self):
        return self.log.read_text()

    def backups(self):
        return list((self.root / "etc/openwrt-scripts/switch-manager-backups").glob("migration.*"))

    def test_apk_fresh_no_vpn(self):
        self.execute()
        calls = self.calls()
        self.assertIn(f"{RELEASES}/download/v0.2.0/{APK}", calls)
        self.assertIn("apk add luci-base rpcd-mod-file jsonfilter", calls)
        self.assertRegex(calls, r"apk add --allow-untrusted .*\.apk")
        self.assertNotIn("opkg ", calls)
        self.assertNotIn("uci -q set", calls)
        self.assertIn("enabled '0'", self.cfg.read_text())

    def test_ipk(self):
        self.board("cudy,tr3000-v1")
        self.firmware("24.10.5")
        self.execute()
        self.assertIn(f"{RELEASES}/download/v0.2.0/{IPK}", self.calls())
        self.assertRegex(self.calls(), r"opkg install .*\.ipk")
        self.assertNotIn("apk add", self.calls())

    def test_future_version_from_manifest(self):
        name = "luci-app-switch-manager-0.3.8-r2.apk"
        content = b"next release"
        (self.root / "fixtures" / name).write_bytes(content)
        self.manifest({name: content})
        self.execute()
        self.assertIn(f"{RELEASES}/download/v0.3.8/{name}", self.calls())

    def test_migration_and_config_preserved(self):
        original = "config switch 'main'\n option target 'init:tachyon'\n option enabled '1'\n"
        self.cfg.write_text(original)
        self.legacy()
        self.legacy("10-vpn-switch.bak.20261226")
        unrelated = self.hotplug / "00-other"
        unrelated.write_text("unrelated")
        self.execute()
        backup, = self.backups()
        self.assertEqual({p.name for p in backup.iterdir()}, {"10-vpn-switch", "10-vpn-switch.bak.20261226"})
        self.assertEqual((backup / "10-vpn-switch").stat().st_mode & 0o777, 0o751)
        self.assertEqual((backup / "10-vpn-switch").read_text(), "# original handler\n")
        self.assertEqual(unrelated.read_text(), "unrelated")
        self.assertEqual(self.cfg.read_text(), original)
        self.execute()
        self.assertEqual(self.backups(), [backup])
        self.assertEqual(self.cfg.read_text(), original)

    def test_package_failure_keeps_legacy(self):
        f = self.legacy()
        self.execute(ok=False, FAIL_INSTALL="1")
        self.assertTrue(f.exists())
        self.assertEqual(self.backups(), [])

    def test_failed_migration_rolls_back(self):
        f = self.legacy()
        other = self.legacy("10-vpn-switch.bak.1")
        self.script("bin/mv", '''
case "$1" in
    */hotplug.d/button/*.bak.1) exit 1 ;;
esac
exec /bin/mv "$@"
''')
        self.execute(ok=False)
        self.assertTrue(f.exists())
        self.assertTrue(other.exists())
        self.assertEqual(self.backups(), [])

    def test_inventory_conflict_rolls_back(self):
        f = self.legacy()
        self.execute(ok=False, INVENTORY_CONFLICT="1")
        self.assertTrue(f.exists())
        self.assertEqual(self.backups(), [])

    def test_checksum_mismatch(self):
        f = self.legacy()
        (self.root / "fixtures" / APK).write_bytes(b"corrupted")
        self.execute(ok=False)
        self.assertTrue(f.exists())
        self.assertNotIn("apk add", self.calls())

    def test_manifest_no_compatible_or_duplicate(self):
        for records, extra in [
            ({IPK: PAYLOAD[IPK]}, ""),
            (PAYLOAD, f"{hashlib.sha256(PAYLOAD[APK]).hexdigest()}  {APK}\n"),
            ({}, f"{'a'*64}  ../../{APK}\n"),
            ({}, f"bad  {APK}\n")
        ]:
            with self.subTest(extra=extra):
                self.manifest(records, extra)
                self.execute(ok=False)
        self.assertNotIn("apk add", self.calls())

    def test_firmware_board_arch_rejection(self):
        for version, arch, board in [
            ("25.12.7", "aarch64_cortex-a53", "cudy,wr3000p-v1"),
            ("23.05.5", "aarch64_cortex-a53", "cudy,tr3000-v1"),
            ("25.12-SNAPSHOT", "aarch64_cortex-a53", "cudy,tr3000-v1"),
            ("24.10.5", "mips_24kc", "cudy,tr3000-v1"),
            ("25.12.7-rc1", "aarch64_cortex-a53", "cudy,tr3000-v1")
        ]:
            with self.subTest(version=version, board=board):
                self.firmware(version, arch)
                self.board(board)
                self.execute(ok=False)
        self.assertEqual(self.calls(), "")

    def test_other_button_conflicts(self):
        self.legacy()
        (self.root / "etc/rc.button/BTN_0").touch()
        self.execute(ok=False)
        (self.root / "etc/rc.button/BTN_0").unlink()
        self.execute(ok=False, SYSTEM_CONFIG="system.cfg.button='BTN_0'")
        self.assertNotIn("curl", self.calls())
        self.assertTrue((self.hotplug / "10-vpn-switch").exists())

    def test_pending_config(self):
        self.cfg.touch()
        self.execute(ok=False, PENDING="switch_manager.main.target='none'")
        self.assertNotIn("curl", self.calls())

    def test_download_failure(self):
        f = self.legacy()
        for phase in ["manifest", "package"]:
            self.execute(ok=False, FAIL_DOWNLOAD=phase)
            self.assertTrue(f.exists())
        self.assertNotIn("apk add", self.calls())

    def test_dependency_or_index_failure(self):
        f = self.legacy()
        self.execute(ok=False, FAIL_UPDATE="1")
        self.execute(ok=False, FAIL_DEPS="1")
        self.assertTrue(f.exists())
        self.assertNotIn("--allow-untrusted", self.calls())

    def test_existing_lock(self):
        lock = self.root / "tmp/switch-manager-install.lock"
        lock.mkdir()
        self.execute(ok=False)
        self.assertTrue(lock.is_dir())
        self.assertNotIn("curl", self.calls())

    def test_legacy_entry_point(self):
        self.execute(name="install_vpn_switch.sh")
        self.assertIn("apk add --allow-untrusted", self.calls())

    def mock_all(self):
        p = self.root / "modules/install_all.sh"
        source = p.read_text()
        # Replace unrelated mutating routines at the point of invocation.
        # Keep real argument parsing, board detection, Switch Manager dispatch,
        # and main control flow.
        overrides = "\n".join(f'{name}() {{ echo "{name}" >> "$TESTLOG"; }}' for name in
            ["detect_openwrt", "detect_pkg_manager", "configure_basic_system",
             "install_common_tools", "configure_luci_language", "install_passwall2_all", "install_argon_all"])
        source = source.replace('main "$@"', overrides + '\nmain "$@"')
        p.write_text(source)
        self.script("modules/install_switch_manager.sh", 'echo "switch-module" >> "$TESTLOG"')

    def test_switch_only_isolation(self):
        self.mock_all()
        self.execute("--switch-only", name="install_all.sh")
        self.assertEqual(self.calls(), "switch-module\n")

    def test_full_and_no_switch(self):
        self.mock_all()
        expected = ["detect_openwrt", "detect_pkg_manager", "configure_basic_system",
                    "install_common_tools", "configure_luci_language", "install_passwall2_all", "install_argon_all"]
        self.execute(name="install_all.sh")
        self.assertEqual(self.calls().splitlines(), expected + ["switch-module"])
        self.log.write_text("")
        self.execute("--no-switch", name="install_all.sh")
        self.assertEqual(self.calls().splitlines(), expected)

    def test_unsupported_board_skip(self):
        self.mock_all()
        self.board("cudy,wr3000p-v1")
        self.execute(name="install_all.sh")
        self.assertNotIn("switch-module", self.calls())
        self.log.write_text("")
        self.execute("--switch-only", name="install_all.sh", ok=False)
        self.assertEqual(self.calls(), "")

    def test_existing_only_options_and_conflict(self):
        self.mock_all()
        self.execute("--passwall-only", name="install_all.sh")
        self.assertIn("install_passwall2_all", self.calls())
        self.assertNotIn("install_argon_all", self.calls())
        self.assertNotIn("switch-module", self.calls())
        self.log.write_text("")
        self.execute("--argon-only", name="install_all.sh")
        self.assertIn("install_argon_all", self.calls())
        self.assertNotIn("install_passwall2_all", self.calls())
        self.assertNotIn("switch-module", self.calls())
        self.log.write_text("")
        for flags in [("--switch-only", "--no-switch"),
                      ("--no-switch", "--switch-only"),
                      ("--switch-only", "--passwall-only"), ("--unknown",)]:
            self.execute(*flags, name="install_all.sh", ok=False)
        self.assertEqual(self.calls(), "")

    def test_remote_module_download(self):
        self.mock_all()
        (self.root / "modules/install_switch_manager.sh").unlink()
        self.script("bin/wget", '''
echo "wget $*" >> "$TESTLOG"
while [ "$#" -gt 2 ]; do shift; done
[ "$2" = https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_switch_manager.sh ] || exit 1
printf 'echo remote-module >> "$TESTLOG"\n' > "$1"
[ "${PARTIAL:-0}" = 0 ]
''')
        self.execute("--switch-only", name="install_all.sh")
        self.assertIn("remote-module", self.calls())
        self.log.write_text("")
        self.execute("--switch-only", name="install_all.sh", ok=False, PARTIAL="1")
        self.assertNotIn("remote-module\n", self.calls())

if __name__ == "__main__":
    unittest.main()
