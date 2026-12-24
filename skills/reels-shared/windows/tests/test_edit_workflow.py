import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from broll import read_brief, register, request
from category import GROUPS, REPO, check, new_plan


class EditWorkflow(unittest.TestCase):
    def test_catalog_is_discoverable_and_dependencies_exist(self):
        manifest = json.loads((REPO / "skills.json").read_text(encoding="utf-8"))
        names = {*manifest["always"], *manifest["skills"]}
        folders = {p.parent.name for p in (REPO / "skills").glob("*/SKILL.md")}
        self.assertEqual(folders, names)
        for name in names:
            recipe = (REPO / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            metadata = yaml.safe_load(recipe.split("---", 2)[1])
            self.assertEqual(metadata["name"], name)
            self.assertTrue(0 < len(metadata["description"]) <= 1024)
            self.assertTrue(set(manifest["skills"].get(name, {}).get("needs", [])) <= names)
        self.assertEqual([len(new_plan(g, 30, "30000/1001")["applications"]) for g in GROUPS], [15, 1, 9, 6])

    def test_full_coverage_overlap_and_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            plan = new_plan("youtube", 180, "30000/1001")
            self.assertTrue(check(plan, work))
            for i, row in enumerate(plan["applications"]):
                row.update(role="focal", from_frame=30 * i, until_frame=30 * (i + 1),
                           applied_to=f"The selected phrase at frame {30 * i}", evidence="qa.txt")
            self.assertEqual(check(plan, work), [])
            self.assertTrue(check(plan, work, True))
            (work / "qa.txt").write_text("Example edit decision", encoding="utf-8")
            self.assertEqual(check(plan, work, True), [])
            plan["applications"][1]["from_frame"] = 29
            self.assertTrue(any("overlap" in err for err in check(plan, work)))
            plan["applications"].pop()
            self.assertTrue(any("exactly one" in err for err in check(plan, work)))

    def test_broll_handoff_preserves_still_and_rejects_flat_alpha(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            shot = {"id": "test-object", "line": "A timed handoff", "aspect": "9:16",
                    "prompt": "An isolated timer", "cutout": True}
            brief = work / "shot.json"
            brief.write_text(json.dumps(shot), encoding="utf-8")
            self.assertTrue(request(read_brief(brief))["transparent_background"])
            image = work / "matte.png"
            pixels = Image.new("RGBA", (9, 16), (16, 64, 128, 255))
            pixels.save(image)
            with self.assertRaisesRegex(ValueError, "transparency"):
                register(shot, image, work)
            pixels.putpixel((0, 0), (0, 0, 0, 0))
            pixels.save(image)
            saved = register(shot, image, work)
            self.assertEqual(saved.read_bytes(), image.read_bytes())
            self.assertEqual(register(shot, image, work), saved)
            with self.assertRaisesRegex(ValueError, "already in use"):
                register({**shot, "line": "A different sentence"}, image, work)


if __name__ == "__main__":
    unittest.main()
