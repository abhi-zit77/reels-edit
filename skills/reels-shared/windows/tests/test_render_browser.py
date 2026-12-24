"""Exercise discovery without a browser download or access to a real user profile."""

import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import render_bridge
from render_browser import HF_HEADLESS_VERSION, configure_browser, windows_browser


class RenderBrowserTests(unittest.TestCase):
    def test_hybrid_audio_keeps_an_existing_aac_master(self):
        self.assertEqual(
            render_bridge.audio_output_options({"codec_name": "aac"}, 0),
            ["-map", "0:a:0", "-c:a", "copy"],
        )
        pcm = render_bridge.audio_output_options({"codec_name": "pcm_s24le"}, 2)
        self.assertEqual(pcm[:4], ["-map", "2:a:0", "-c:a", "aac"])
        self.assertEqual(render_bridge.audio_output_options(None, 0), ["-an"])

    def test_low_memory_keeps_rate_and_delivery_settings(self):
        with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
            project = Path(folder)
            (project / "index.html").write_text("<main></main>", encoding="utf-8")
            output = project / "result.mp4"
            command: list[str] = []

            def capture(args, **kwargs):
                command.extend(args)
                Path(args[args.index("--output") + 1]).write_bytes(b"stub")

            stack.enter_context(patch.object(render_bridge, "node_cli", return_value=["node", "cli"]))
            stack.enter_context(patch.object(render_bridge, "node_environment", return_value={}))
            stack.enter_context(patch.object(render_bridge.subprocess, "run", side_effect=capture))
            stack.enter_context(
                patch.object(render_bridge, "video", return_value={"avg_frame_rate": "30000/1001"})
            )
            stack.enter_context(
                patch.object(
                    sys,
                    "argv",
                    [
                        "bridge",
                        "hyperframes",
                        str(project),
                        str(output),
                        "--low-memory",
                        "--workers",
                        "4",
                        "--fps",
                        "30000/1001",
                    ],
                )
            )
            render_bridge.main()
            self.assertIn("--low-memory-mode", command)
            for key, value in (
                ("--workers", "1"),
                ("--fps", "30000/1001"),
                ("--quality", "delivery"),
                ("--crf", "16"),
            ):
                self.assertEqual(command[command.index(key) + 1], value)

    def test_cache_prefers_pinned_headless_build_to_newer_and_installed_chrome(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / ".cache/hyperframes/chrome/chrome-headless-shell"
            selected = None
            for build in ("152.0.7977.30", "199.1.2.3", HF_HEADLESS_VERSION):
                exe = cache / f"win64-{build}/chrome-headless-shell-win64/chrome-headless-shell.exe"
                exe.parent.mkdir(parents=True)
                exe.write_bytes(b"local shell")
                if build == HF_HEADLESS_VERSION:
                    selected = exe
            chrome = root / "Google/Chrome/Application/chrome.exe"
            chrome.parent.mkdir(parents=True)
            chrome.write_bytes(b"system Chrome")
            env = {"USERPROFILE": directory, "ProgramFiles": directory}
            self.assertEqual(windows_browser(env), str(selected))

    def test_explicit_browser_paths_stay_engine_specific(self):
        env = {"REELS_BROWSER": "A", "HYPERFRAMES_BROWSER_PATH": "B", "CHROME": "C"}
        self.assertEqual(configure_browser(env), "A")
        self.assertEqual(
            (env["REELS_BROWSER"], env["HYPERFRAMES_BROWSER_PATH"], env["CHROME"]), ("A", "B", "C")
        )
        self.assertEqual(env["PUPPETEER_EXECUTABLE_PATH"], "B")

    def test_installed_edge_before_renderer_download(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            edge = root / "Microsoft/Edge/Application/msedge.exe"
            edge.parent.mkdir(parents=True)
            edge.write_bytes(b"system Edge")
            env = {"USERPROFILE": directory, "ProgramFiles(x86)": directory}
            with patch("render_browser.cached_browser", return_value=None):
                self.assertEqual(windows_browser(env), str(edge))


if __name__ == "__main__":
    unittest.main()
