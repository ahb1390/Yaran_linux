"""Integration tests for multi-volume 7z release packaging."""

from __future__ import annotations

import hashlib
import os
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_SCRIPT = ROOT / "scripts" / "package-release-isos.sh"
SEVEN_ZIP = shutil.which("7z")
GITHUB_ASSET_LIMIT = 2147483648


def run_script(script, *args, cwd=None, env=None):
    environment = dict(os.environ)
    environment.update(env or {})
    return subprocess.run(
        ["bash", str(script), *[str(arg) for arg in args]],
        cwd=str(cwd) if cwd is not None else None,
        env=environment,
        capture_output=True,
        text=True,
        timeout=300,
    )


def write_iso(directory, name, size, seed=1, with_checksum=True):
    payload = random.Random(seed).randbytes(size)
    iso = Path(directory) / name
    iso.write_bytes(payload)
    if with_checksum:
        digest = hashlib.sha256(payload).hexdigest()
        Path(directory, name + ".sha256").write_text(f"{digest}  {name}\n")
    return payload


@unittest.skipUnless(SEVEN_ZIP, "7-Zip is required for archive integration tests")
class ReleasePackageRoundTripTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.work = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.out = self.work / "output"
        self.out.mkdir()

    def package(self, **env):
        environment = {"SEVEN_ZIP": SEVEN_ZIP}
        environment.update({key: str(value) for key, value in env.items()})
        return run_script(PACKAGE_SCRIPT, self.out, env=environment)

    def test_creates_verified_numbered_volumes_and_preserves_iso_checksum(self):
        iso_name = "Yaran-test.iso"
        payload = write_iso(self.out, iso_name, 5 * 1024 * 1024 + 19)

        result = self.package(VOLUME_BYTES=2 * 1024 * 1024)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.out / iso_name).exists())
        self.assertTrue((self.out / f"{iso_name}.sha256").is_file())

        volumes = sorted(self.out.glob("Yaran-test.7z.[0-9]*"))
        self.assertGreaterEqual(len(volumes), 2)
        for volume in volumes:
            self.assertGreater(volume.stat().st_size, 0)
            self.assertLess(volume.stat().st_size, GITHUB_ASSET_LIMIT)

        manifest = self.out / "Yaran-test.7z.parts.sha256"
        self.assertTrue(manifest.is_file())
        checked = subprocess.run(
            ["sha256sum", "--check", manifest.name],
            cwd=self.out,
            capture_output=True,
            text=True,
        )
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)

        extract_dir = self.work / "extracted"
        extract_dir.mkdir()
        extract = subprocess.run(
            [SEVEN_ZIP, "x", "-y", f"-o{extract_dir}", str(volumes[0])],
            capture_output=True,
            text=True,
            timeout=300,
        )
        self.assertEqual(extract.returncode, 0, extract.stdout + extract.stderr)
        rebuilt_iso = extract_dir / iso_name
        self.assertTrue(rebuilt_iso.is_file())
        self.assertEqual(rebuilt_iso.read_bytes(), payload)

        shutil.copy2(
            self.out / f"{iso_name}.sha256",
            extract_dir / f"{iso_name}.sha256",
        )
        iso_check = subprocess.run(
            ["sha256sum", "--check", f"{iso_name}.sha256"],
            cwd=extract_dir,
            capture_output=True,
            text=True,
        )
        self.assertEqual(iso_check.returncode, 0, iso_check.stdout + iso_check.stderr)

    def test_stale_volumes_are_removed_before_repackaging(self):
        iso_name = "Yaran-test.iso"
        write_iso(self.out, iso_name, 128 * 1024)
        stale = self.out / "Yaran-test.7z.099"
        stale.write_bytes(b"stale-volume")

        result = self.package(VOLUME_BYTES=64 * 1024)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(stale.exists())
        self.assertTrue((self.out / "Yaran-test.7z.001").is_file())

    def test_missing_original_checksum_keeps_the_iso_untouched(self):
        iso_name = "Yaran-test.iso"
        write_iso(self.out, iso_name, 128 * 1024, with_checksum=False)

        result = self.package(VOLUME_BYTES=64 * 1024)

        self.assertNotEqual(result.returncode, 0)
        self.assertTrue((self.out / iso_name).is_file())
        self.assertEqual(list(self.out.glob("Yaran-test.7z.[0-9]*")), [])

    def test_wrong_original_checksum_keeps_the_iso_untouched(self):
        iso_name = "Yaran-test.iso"
        write_iso(self.out, iso_name, 128 * 1024)
        (self.out / f"{iso_name}.sha256").write_text(f'{"0" * 64}  {iso_name}\n')

        result = self.package(VOLUME_BYTES=64 * 1024)

        self.assertNotEqual(result.returncode, 0)
        self.assertTrue((self.out / iso_name).is_file())
        self.assertEqual(list(self.out.glob("Yaran-test.7z.[0-9]*")), [])

    def test_volume_size_must_be_below_github_asset_limit(self):
        iso_name = "Yaran-test.iso"
        write_iso(self.out, iso_name, 4096)

        result = self.package(VOLUME_BYTES=2000, MAX_ASSET_BYTES=2000)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("strictly below", result.stderr)
        self.assertTrue((self.out / iso_name).is_file())

    def test_fails_when_output_directory_has_no_iso(self):
        result = self.package(VOLUME_BYTES=1024)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no ISO files", result.stderr)


if __name__ == "__main__":
    unittest.main()
