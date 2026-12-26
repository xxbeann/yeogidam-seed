"""내용 형식 검사와 AWS 문서가 서로 맞는지 본다: python3 server/test_content.py (DB 와 AWS 가 필요 없다)"""
import copy
import glob
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import content as ct  # noqa: E402

PLACE = {"kakao_place_id": "123", "name": "가게 '따옴표' \\", "latitude": 37.5, "longitude": 127.0, "address": "서울",
         "opening_hours": [{"dayOfWeek": "MONDAY", "periods": [{"opensAt": "10:00", "closesAt": "24:00"}]}], "menus": [{"name": "국밥", "price": None}]}
GOOD = {"version": 1, "round": "2026-12-27", "seed_commit": "abcdef0", "checked_until": "2026-12-26 00:00:00.000000", "last_batch_id": 1,
        "fill": {"posts": [{"shortcode": "Dabcdefgh_-", "rds_media_id": 1, "kakao_place_ids": ["123"]}], "places": [PLACE]},
        "relink": {"items": [{"shortcode": "Dabcdefgh_-", "wrong_place_id": 1, "media_id": 1, "remove": False, "correct": PLACE}],
                   "adds": [{"shortcode": "Dabcdefgh_-", "order": 1, "place": PLACE}], "lists": []},
        "place_info": {"places": [{"placeId": 1, "kakaoPlaceId": "123", "menus": PLACE["menus"]}]}}


class ContentTest(unittest.TestCase):
    def rejected(self, change):
        c = copy.deepcopy(GOOD)
        change(c)
        with self.assertRaises(ct.Rejected):
            ct.validate(c)

    def test_good(self):
        ct.validate(copy.deepcopy(GOOD))
        self.assertEqual(ct.sizes(GOOD), {"fillPosts": 1, "fillPlaces": 1, "relinkChanges": 1, "relinkRemovals": 0, "relinkAdds": 1, "placeInfo": 1, "photos": 0})

    def test_photo_and_caption(self):
        c = copy.deepcopy(GOOD)
        c["fill"]["places"][0]["photo"] = True
        c["fill"]["posts"][0].update(author_username="a", description="첫 줄\n둘째 줄\t'따옴표'\u2028")
        self.assertEqual(ct.photo_ids(ct.validate(c)), {"123"})
        self.rejected(lambda c: c["fill"]["places"][0].update(photo="yeogidam/prod/x.webp"))
        for value in ("a\x00b", "{{SEED}}", "가" * 5001, 1):
            self.rejected(lambda c: c["fill"]["posts"][0].update(description=value))

    def test_line_separator_in_caption(self):
        """캡션에 U+2028 같은 글자가 있어도 읽기 줄이 깨지지 않는다."""
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "batch"))
        import gate
        rows = [{"kind": "failed", "memberIds": "91,92", "caption": "가\u2028나\u0085다"}, {"kind": "failed", "memberIds": "92", "caption": "라"}]
        out = gate.strip_members("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
        self.assertEqual([("m1,m2", rows[0]["caption"]), ("m2", "라")],
                         [(json.loads(x)["memberIds"], json.loads(x)["caption"]) for x in out.rstrip("\n").split("\n")])

    def test_google_place_without_category(self):
        c = copy.deepcopy(GOOD)
        c["relink"]["google_api"] = {"ChIJabcdefgh": {"id": "ChIJabcdefgh", "name": "가", "address": "나", "country": "JP", "latitude": 1.0, "longitude": 1.0,
                                                      "establishment": True, "category": None, "types": None}}
        ct.validate(c)

    def test_unknown_fields(self):
        self.rejected(lambda c: c.update(sql="DROP TABLE media"))
        self.rejected(lambda c: c["fill"]["places"][0].update(extra=1))

    def test_values(self):
        for key, value in (("kakao_place_id", "1' OR 1=1"), ("kakao_place_id", "123\n"), ("kakao_place_id", 123), ("name", "a\nb"), ("name", "a\x00b"),
                           ("name", "{{ADD_ROWS}}"), ("name", "가" * 256), ("latitude", "37"), ("latitude", float("nan")), ("latitude", True)):
            with self.subTest(key=key, value=repr(value)[:30]):
                self.rejected(lambda c: c["fill"]["places"][0].update({key: value}))

    def test_missing_correct_is_not_removal(self):
        self.rejected(lambda c: c["relink"]["items"][0].pop("correct"))
        self.rejected(lambda c: c["relink"]["items"][0].update(remove=True))

    def test_empty(self):
        self.rejected(lambda c: [c.pop(k) for k in ("fill", "relink", "place_info")])


class DocumentTest(unittest.TestCase):
    def test_every_parameter_is_checked_and_quoted(self):
        docs = glob.glob(os.path.join(HERE, "ssm", "*.json"))
        self.assertEqual(len(docs), 4)
        for path in docs:
            doc = json.load(open(path, encoding="utf-8"))
            command = doc["mainSteps"][0]["inputs"]["runCommand"]
            self.assertEqual(len(command), 1)
            for name, p in doc["parameters"].items():
                pattern = p["allowedPattern"]
                self.assertTrue(pattern.startswith("^") and pattern.endswith("$"), name)
                self.assertIn("'{{ " + name + " }}'", command[0])
                for bad in ("'", "\"", "$(id)", "`id`", "a;b", "a|b", "a&b", "a\\b", "x' OR 1=1 -- "):
                    self.assertIsNone(re.search(pattern, bad), f"{name} {bad}")


if __name__ == "__main__":
    unittest.main()
