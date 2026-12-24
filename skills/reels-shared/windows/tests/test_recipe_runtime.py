"""Regression tests for the Windows recipe entry point and local animation assets."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

WINDOWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINDOWS))

import offline_gsap
from hf_cli import render_target
from reels_runtime import (
    HF_PACKAGE,
    hyperframes_command,
    native_command,
    set_environment,
)


class RecipeRuntimeTests(unittest.TestCase):
    def test_non_english_edit_preserves_original_word_times(self):
        with tempfile.TemporaryDirectory() as tmp:
            words = Path(tmp) / "words.json"
            words.write_text('[["bonjour",0.15,0.71]]', encoding="utf-8")
            original = words.read_bytes()
            aligner = WINDOWS.parents[1] / "gradient-backdrop-explainer/tools/align.py"
            result = subprocess.run(
                [sys.executable, aligner, Path(tmp) / "voice.wav", words, "fr-FR"],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Keeping the transcribed word times", result.stdout)
            self.assertEqual(words.read_bytes(), original)

    def test_launcher_never_invokes_cmd_for_hyperframes(self):
        with patch.dict(os.environ, clear=False):
            set_environment()
            command = hyperframes_command(HF_PACKAGE)
            self.assertEqual(command[0], sys.executable)
            self.assertEqual(Path(command[1]).name, "hf_cli.py")

    def test_unknown_native_command_errors(self):
        with self.assertRaisesRegex(ValueError, "Unknown native tool"):
            native_command("unsupported")

    def test_ignores_output_argument_when_finding_project(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "My #2 edit"
            project.mkdir()
            (project / "index.html").write_text("<html></html>", encoding="utf-8")
            self.assertEqual(
                render_target(
                    ["snapshot", "--at", "0.4", "-o", str(project), str(project)]
                ),
                project,
            )
            self.assertIsNone(render_target(["--version"]))

    def test_nested_html_pins_independent_versions_and_survives_rebuilds(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            modules, edit = root / "modules", root / "Video's next cut"
            nested = edit / "compositions"
            nested.mkdir(parents=True)
            for version, package in offline_gsap.PACKAGES.items():
                dist = modules / package / "dist"
                dist.mkdir(parents=True)
                (dist / "gsap.min.js").write_text(
                    "fixture " + version, encoding="utf-8"
                )
            make_html = lambda version: (
                f'<script src="https://cdn.jsdelivr.net/npm/gsap@{version}/dist/gsap.min.js"></script>'
            )
            index = edit / "index.html"
            scene = nested / "scene.html"
            index.write_text(
                make_html("3.14.2")
                + '<div data-composition-src="compositions/scene.html#frame"></div>',
                encoding="utf-8",
            )
            scene.write_text(make_html("3.15.0"), encoding="utf-8")
            with patch.object(offline_gsap, "MODULES", modules):
                self.assertEqual(
                    set(offline_gsap.prepare_project(edit)), {index, scene}
                )
                self.assertEqual(offline_gsap.prepare_project(edit), [])
                self.assertIn(
                    '"assets/reels-vendor/gsap-3.14.2.min.js"', index.read_text()
                )
                self.assertIn(
                    '"../assets/reels-vendor/gsap-3.15.0.min.js"', scene.read_text()
                )
                self.assertEqual(
                    (edit / "assets/reels-vendor/gsap-3.15.0.min.js").read_text(),
                    "fixture 3.15.0",
                )
                index.write_text(make_html("3.14.2"), encoding="utf-8")
                self.assertEqual(offline_gsap.prepare_project(edit), [index])


if __name__ == "__main__":
    unittest.main()
