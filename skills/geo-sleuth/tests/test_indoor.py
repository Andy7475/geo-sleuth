#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "pillow-heif", "numpy", "opencv-python-headless", "playwright"]
# ///
"""Offline regressions for the indoor tools and the board rules they need. Run: uv run skills/geo-sleuth/tests/test_indoor.py"""
from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import board  # noqa: E402
import clues  # noqa: E402
import codes  # noqa: E402
import match  # noqa: E402
import refs  # noqa: E402
import revimg  # noqa: E402
import standards  # noqa: E402


class StandardsTests(unittest.TestCase):
    def iso(self, text):
        return {r["iso"] for r in standards.match(standards.parse(text))[0]}

    def test_standards_intersect(self):
        both = self.iso("plug=G currency=£ drive=left")
        self.assertIn("GB", both)
        self.assertNotIn("IE", both)
        self.assertTrue({"FR", "BE", "CH", "CA"} <= self.iso("lang=fr") and "DE" not in self.iso("lang=fr"))
        self.assertTrue({"TW", "HK", "MO"} <= self.iso("script=Hant") and "CN" not in self.iso("script=Hant"))
        self.assertIn("US", self.iso("paper=us-letter temp=fahrenheit"))

    def test_wrong_input_is_named_not_ignored(self):
        for bad in ("socket=G", "plug=Z", "drive=middle", "", "plug="):
            self.assertEqual(clues.lookup_standards(bad)["status"], "not_applicable", bad)

    def test_names_match_the_other_tables(self):
        names = {r["name"] for r in standards.countries().values()}
        self.assertTrue({"United Kingdom", "United States", "Germany"} <= names)
        self.assertEqual(len(standards.countries()), 250)

    def test_barcode_prefix(self):
        self.assertIn("Germany", clues.lookup_barcode("4006381333931")["matches"][0]["note"])
        self.assertEqual(clues.lookup_barcode("12")["status"], "not_applicable")


class CodesTests(unittest.TestCase):
    def test_qr_is_decoded_and_the_password_removed(self):
        qr = cv2.QRCodeEncoder_create().encode("WIFI:T:WPA;S:Cafe Blau;P:hunter2;;")
        qr = cv2.copyMakeBorder(cv2.resize(qr, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST), 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)
        res = codes.detect(Image.fromarray(qr).convert("RGB"))
        self.assertEqual([c.get("ssid") for c in res["codes"]], ["Cafe Blau"])
        self.assertNotIn("hunter2", json.dumps(res))

    def test_private_fields_are_removed(self):
        card = codes.interpret("BEGIN:VCARD\nN:Doe;John;;;\nFN:John Doe\nORG:Hotel X\nADR:;;Ring 1;Wien;;1010;Austria\nEND:VCARD")
        self.assertEqual(card["org"], "Hotel X")
        self.assertNotIn("John", card["redacted"])
        bill = codes.interpret("SPC\n0200\n1\nCH4431999123000889012\nS\nRobert Schneider AG\nRue du Lac\n1268\n2501\nBiel\nCH")
        self.assertEqual(bill["country"], "CH")
        self.assertNotIn("889012", bill["redacted"])

    def test_payment_qr_names_the_merchant(self):
        t = lambda tag, v: f"{tag}{len(v):02d}{v}"  # noqa: E731
        r = codes.interpret(t("00", "01") + t("26", t("00", "br.gov.bcb.pix")) + t("58", "BR") + t("59", "PADARIA CENTRAL") + t("60", "SAO PAULO"))
        self.assertEqual((r["merchant_name"], r["merchant_city"], r["scheme_country"]), ("PADARIA CENTRAL", "SAO PAULO", "BR"))

    def test_chinese_and_russian_addresses_are_not_to_be_opened(self):
        self.assertIn("don't open", codes.interpret("https://u.wechat.qq.com/abc")["note"])
        self.assertIn("don't open", codes.interpret("https://yandex.ru/maps/1")["note"])
        self.assertNotIn("don't open", codes.interpret("https://hotel.example/wifi").get("note", ""))


class BoardRuleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        (self.d / "cmp.jpg").write_bytes(b"x")
        (self.d / "evidence.jpg").write_bytes(b"x")
        self.b("init", "--photo", "p.jpg", "--scene", "indoor")

    def b(self, *args, ok=True):
        r = subprocess.run([sys.executable, str(SCRIPTS / "board.py"), *args], cwd=self.d, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def rows(self, level="point"):
        return board._scores(json.loads((self.d / "board.json").read_text(encoding="utf-8")), level, "none")

    def match(self, *targets):
        self.b("clue", "same room", "--kind", "match", "--status", "matched", "--file", "cmp.jpg", "--features", "arched window; coffered ceiling; stone fireplace")
        self.b("evidence", "--clue", "K1", *[x for t in targets for x in ("--for", t)], "--file", "cmp.jpg")

    def test_a_lone_candidate_is_never_certain(self):
        self.b("add", "Hotel A", "--level", "point")
        self.assertAlmostEqual(self.rows()[0]["share"], 0.5)
        self.assertIn("(unlisted)", self.b("rank"))

    def test_evidence_against_everything_points_off_the_board(self):
        self.b("add", "Hotel A", "Hotel B", "--level", "point")
        self.b("clue", "flat ceiling", "--kind", "view", "--status", "observed")
        self.b("evidence", "--clue", "K1", "--against", "Hotel A:0.2", "--against", "Hotel B:0.2")
        self.assertIn("probably not on the board", self.b("next"))

    def test_clues_of_one_group_count_once(self):
        self.b("add", "Hotel A", "Hotel B", "--level", "point")
        for k, lr in (("K1", 3), ("K2", 5), ("K3", 2)):
            self.b("clue", f"decor {k}", "--kind", "decor", "--status", "observed", "--group", "decor")
            self.b("evidence", "--clue", k, "--for", f"Hotel A:{lr}")
        self.assertAlmostEqual(self.rows()[0]["share"], 5 / 7)

    def test_matched_needs_three_features_and_a_file(self):
        base = ("clue", "x", "--kind", "match", "--status", "matched")
        self.b(*base, "--file", "cmp.jpg", "--features", "window; ceiling", ok=False)
        self.b(*base, "--file", "cmp.jpg", "--features", "window; window; Window", ok=False)
        self.b(*base, "--features", "window; ceiling; stairs", ok=False)
        self.b(*base, "--file", "cmp.jpg", "--features", "window; ceiling; stairs")

    def test_match_that_fits_a_rival_fails(self):
        self.b("add", "Hotel A", "Hotel B", "--level", "point")
        self.match("Hotel A:30", "Hotel B:20")
        out = self.b("check")
        self.assertIn("shared design", out)
        self.assertIn("has FAIL", out)

    def test_rival_comparison_is_asked_for_and_recognised(self):
        self.b("add", "Hotel A", "Hotel B", "--level", "point")
        self.match("Hotel A:30")
        self.assertIn("no rival was compared", self.b("check"))
        self.b("searched", "photos of Hotel B", "--for", "Hotel B", "--status", "blocked")
        out = self.b("check")
        self.assertIn("no rival was compared", out)
        self.assertIn("photos of Hotel B (blocked)", out)
        self.b("searched", "photos of Hotel B", "--for", "Hotel B", "--status", "results", "--file", "cmp.jpg")
        out = self.b("check")
        self.assertIn("rivals compared: Hotel B", out)
        self.assertIn("Result: pass", out)

    def test_standards_rank_countries_weakly(self):
        self.b("apply", "--kind", "standards", "--value", "plug=G currency=£ drive=left")
        d = json.loads((self.d / "board.json").read_text(encoding="utf-8"))
        self.assertEqual(d["clues"]["K1"]["status"], "observed")
        self.assertEqual({e["lr"] for e in d["evidence"]}, {5.0})
        self.assertIn("United Kingdom", d["candidates"])

    def test_boards_from_before_this_version_still_load(self):
        p = self.d / "board.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        for k in ("scene", "searches"):
            d.pop(k)
        p.write_text(json.dumps(d), encoding="utf-8")
        self.b("add", "X", "--level", "city")
        for c in ("rank", "next", "check", "report"):
            self.b(c)


class PhotoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)

    def test_patch_similarity_rewards_a_shared_part(self):
        rng = np.random.default_rng(0)
        unit = lambda a: a / np.linalg.norm(a, axis=1, keepdims=True)  # noqa: E731
        q, other = unit(rng.normal(size=(64, 32))), unit(rng.normal(size=(64, 32)))
        half = np.concatenate([q[:32], other[:32]])
        self.assertAlmostEqual(match.patch_similarity(q, q), 1.0, places=5)
        self.assertGreater(match.patch_similarity(q, half), match.patch_similarity(q, other) + 0.3)

    def refs(self, fetch, *args):
        out = io.StringIO()
        with patch.object(refs, "fetch_bytes", side_effect=fetch), patch.object(refs.time, "sleep"), patch.object(sys, "argv", ["refs.py", *args]), \
                patch.object(sys, "stdout", out):
            try:
                refs.main()
                return 0, out.getvalue()
            except SystemExit as e:
                return e.code, out.getvalue()

    def test_reference_photos_are_indexed_with_their_source(self):
        jpg = io.BytesIO()
        Image.new("RGB", (20, 20), "red").save(jpg, "JPEG")
        page = {"query": {"pages": {"1": {"title": "File:Lobby.jpg", "index": 1, "imageinfo": [{"thumburl": "https://thumb.wikimedia.org/a.jpg", "mime": "image/jpeg", "descriptionurl": "https://commons.wikimedia.org/wiki/File:Lobby.jpg"}]}}}}
        code, _ = self.refs(lambda u, *a: json.dumps(page).encode() if "api.php" in u else jpg.getvalue(), "Hotel A", "--sources", "commons", "--out-dir", str(self.d / "r"))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads((self.d / "r/pictures/pictures.json").read_text(encoding="utf-8"))["000"]["title"], "Lobby")
        self.assertEqual(self.refs(None, "Hotel B", "--out-dir", str(self.d / "r"))[0], 2)     # never mixed with another candidate's

    def test_a_failed_source_is_not_reported_as_empty(self):
        def down(*a):
            raise RuntimeError("down")
        self.assertIn("incomplete", str(self.refs(down, "Hotel A", "--out-dir", str(self.d / "r"))[0]))

    def vision(self, reply, project="my-project", **kw):
        photo = self.d / "room.jpg"
        Image.new("RGB", (40, 30), "blue").save(photo)
        calls = []

        def run(cmd, **k):
            calls.append((cmd, k))
            return SimpleNamespace(returncode=0, stdout="tok.en_1\n" if "print-access-token" in cmd else json.dumps(reply), stderr="")
        with patch.object(revimg.subprocess, "run", side_effect=run):
            res = asyncio.run(revimg.run([photo], ["google"], self.d / "out", "direct", google_project=project, **kw))
        return res[0], calls

    def test_google_search_needs_consent_and_a_project(self):
        with self.assertRaises(PermissionError):
            self.vision({})
        res, calls = self.vision({}, project="", allow_upload=True)
        self.assertIn("nothing was uploaded", res["error"])
        self.assertEqual((calls, res.get("uploaded")), ([], None))

    def test_google_reply_is_recorded_and_the_token_stays_off_the_command_line(self):
        web = {"bestGuessLabels": [{"label": "hotel lobby"}], "webEntities": [{"description": "Hotel A", "score": 0.9}],
               "pagesWithMatchingImages": [{"url": "https://hotel.example/p", "pageTitle": "<b>Hotel A</b>", "fullMatchingImages": [{"url": "x"}]}],
               "visuallySimilarImages": [{"url": "https://pics.example/1.jpg"}]}
        res, calls = self.vision({"responses": [{"webDetection": web}]}, allow_upload=True)
        self.assertEqual((res["links"][0]["title"], res["links"][0]["match"], res["guess"]), ("Hotel A", "same picture", ["hotel lobby"]))
        self.assertTrue(res["uploaded"].endswith("image01.jpg"))
        self.assertEqual(len(calls), 2)                                    # token, one API call: no result address was fetched
        self.assertNotIn("tok.en_1", " ".join(calls[1][0]))
        self.assertEqual(list((self.d / "out/upload").glob("*.json")), [])

    def test_google_error_is_not_an_empty_result(self):
        res, _ = self.vision({"responses": [{"error": {"message": "API not enabled"}}]}, allow_upload=True)
        self.assertIn("API not enabled", res["error"])


if __name__ == "__main__":
    unittest.main()
