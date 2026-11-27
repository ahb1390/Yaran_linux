"""Configuration tests for build and multi-volume release workflows."""

from __future__ import annotations

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"

RELEASE_CONFIGS = [
    "Yaran-2.0-amd64-minimal.json",
    "Yaran-2.0-amd64-extended.json",
    "Yaran-2.0-arm64.json",
    "Yaran-Server-2.0-amd64.json",
]
LEGACY_CONFIG = "Yaran-2.0-amd64.json"


def read_workflow(name):
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def parse_workflow(name):
    return yaml.safe_load(read_workflow(name))


def parse_events(name):
    # PyYAML's YAML 1.1 parser reads the unquoted key "on" as True.
    data = parse_workflow(name)
    return data.get(True, data.get("on"))


def matrix_entries(name, job):
    return parse_workflow(name)["jobs"][job]["strategy"]["matrix"]["include"]


class ReleaseMatrixTest(unittest.TestCase):
    def test_release_workflow_runs_only_when_a_release_is_published(self):
        self.assertEqual(
            parse_events("release.yml"),
            {"release": {"types": ["published"]}},
        )

    def test_release_matrix_contains_the_four_public_editions(self):
        configs = [
            entry["config"] for entry in matrix_entries("release.yml", "build")
        ]
        self.assertEqual(configs, RELEASE_CONFIGS)

    def test_release_and_build_matrices_stay_in_sync(self):
        build = [
            entry["config"]
            for entry in matrix_entries("build.yml", "build-desktop")
        ]
        server = parse_workflow("build.yml")["jobs"]["build-server"]["with"]
        build.append(server["config"])
        release = [
            entry["config"] for entry in matrix_entries("release.yml", "build")
        ]
        self.assertEqual(set(build) - set(release), {LEGACY_CONFIG})
        self.assertEqual(set(release) - set(build), set())

    def test_release_reuses_the_shared_image_workflow(self):
        release = parse_workflow("release.yml")["jobs"]["build"]
        self.assertEqual(release["uses"], "./.github/workflows/image.yml")
        self.assertIs(release["with"]["release"], True)
        self.assertFalse(
            parse_workflow("build.yml")["jobs"]["build-server"]["with"].get("release", False)
        )


class ReleaseArchiveWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.text = read_workflow("image.yml")

    def test_7zip_is_installed_before_packaging(self):
        install = self.text.index("name: Install 7-Zip for release packaging")
        package = self.text.index("name: Package ISOs as multi-volume 7z archives")
        self.assertLess(install, package)
        self.assertIn("sudo apt-get install -y 7zip", self.text[install:package])

    def test_package_verify_and_publish_steps_are_ordered_and_release_only(self):
        package = self.text.index("name: Package ISOs as multi-volume 7z archives")
        verify = self.text.index("name: Verify 7z release assets")
        publish = self.text.index("name: Publish release assets")
        self.assertLess(package, verify)
        self.assertLess(verify, publish)
        for offset in (package, verify, publish):
            self.assertIn("if: inputs.release", self.text[offset:offset + 180])

    def test_release_guard_checks_volume_limit_manifests_and_iso_contents(self):
        guard = self.text.split("name: Verify 7z release assets", 1)[1].split(
            "name: Publish release assets", 1
        )[0]
        self.assertIn("limit=2147483648", guard)
        self.assertIn("*.7z.parts.sha256", guard)
        self.assertIn("7z t", guard)
        self.assertIn("sha256sum --check", guard)
        self.assertIn("archive_hash", guard)
        self.assertIn("unsplit ISO", guard)

    def test_only_7z_volumes_and_checksums_are_published(self):
        publish = self.text.split("name: Publish release assets", 1)[1]
        files_block = publish.split("files:", 1)[1]
        patterns = [
            line.strip()
            for line in files_block.splitlines()
            if line.strip().startswith("output/")
        ]
        self.assertEqual(
            patterns,
            [
                "output/*.7z.[0-9]*",
                "output/*.7z.parts.sha256",
                "output/*.iso.sha256",
            ],
        )
        self.assertNotIn("output/*.iso.part[0-9]*", patterns)
        self.assertNotIn("output/*.iso", patterns)

    def test_ci_artifact_keeps_original_iso_and_checksum_before_release_packaging(self):
        artifact = self.text.split("name: Upload image and checksum", 1)[1].split(
            "name: Make build output writable", 1
        )[0]
        package = self.text.index("name: Package ISOs as multi-volume 7z archives")
        upload = self.text.index("name: Upload image and checksum")
        self.assertLess(upload, package)
        self.assertIn("output/*.iso", artifact)
        self.assertIn("output/*.sha256", artifact)

    def test_release_packaging_never_runs_for_regular_builds(self):
        self.assertEqual(self.text.count("if: inputs.release"), 6)
        self.assertIn("default: false", self.text)

    def test_download_instructions_are_appended_once_by_the_minimal_job(self):
        step = self.text.split("name: Append download instructions to release notes", 1)[1]
        self.assertIn("inputs.artifact == 'yaran-amd64-minimal'", step)
        self.assertIn("uses: softprops/action-gh-release@v3", step)
        self.assertIn("body_path: docs/release-download-instructions.md", step)
        self.assertIn("append_body: true", step)
        self.assertTrue((ROOT / "docs" / "release-download-instructions.md").is_file())


class TestDependenciesTest(unittest.TestCase):
    def test_debian_build_container_installs_7zip_before_running_tests(self):
        text = (ROOT / "scripts" / "ci-build.sh").read_text(encoding="utf-8")
        self.assertIn("python3-yaml 7zip", text)
        self.assertLess(text.index("7zip"), text.index("python3 -m unittest"))

    def test_ubuntu_validation_runner_installs_7zip_before_unit_tests(self):
        text = read_workflow("build.yml")
        install = text.index("name: Install 7-Zip for release archive tests")
        tests = text.index("name: Unit tests and manifests")
        self.assertLess(install, tests)
        self.assertIn("sudo apt-get install -y 7zip", text[install:tests])

    def test_archive_test_file_is_present(self):
        self.assertTrue((ROOT / "tests" / "test_release_packages.py").is_file())


class ReleaseDocumentationTest(unittest.TestCase):
    def test_english_and_persian_guides_document_windows_and_linux_extraction(self):
        english = (ROOT / "docs" / "releases.md").read_text(encoding="utf-8")
        persian = (ROOT / "docs" / "releases.fa.md").read_text(encoding="utf-8")
        self.assertIn("Windows", english)
        self.assertIn("7z x", english)
        self.assertIn("v2.1.4", english)
        self.assertIn("ویندوز", persian)
        self.assertIn("7z x", persian)
        self.assertIn("v2.1.4", persian)


if __name__ == "__main__":
    unittest.main()
