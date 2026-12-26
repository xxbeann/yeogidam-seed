"""회차 잠금, 기록, 이어서 기록하기 시험. 저장소에서 필요한 파일만 임시 폴더에 복사해 돌리고, 운영과 디스코드에 접속하지 않는다.

사용(data-migration/에서): python3 batch/test_round_tools.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import ask_discord  # noqa: E402

COPY = ("README.md", "data-migration/BATCHES.md", "data-migration/batch", "seed/scripts", ".claude/skills/data-cleansing/scripts",
        "seed/zones/_review", "seed/zones/_linkaudit/checkpoint.json", "seed/zones/_rdsfailed/excluded.json", "seed/zones/_rdsfailed/seed_data.json",
        "seed/zones/_rdsfailed/targets.tsv")
ROUND = "2099-12-31"


class Rounds(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.root = self.box.name
        for name in COPY:
            src, dst = os.path.join(ROOT, name), os.path.join(self.root, name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copytree(src, dst) if os.path.isdir(src) else shutil.copyfile(src, dst)
        self.dm = os.path.join(self.root, "data-migration")
        self.state = {**self.load("data-migration/batch/round_state.json"), "inProgress": None}
        self.dump("data-migration/batch/round_state.json", self.state)
        with open(self.path("seed/zones/_review/rds_failed.tsv"), encoding="utf-8") as f:
            head, *rows = [x.split("\t") for x in f.read().splitlines() if x.strip()]
        self.failed = sorted(int(r[head.index("media_id")]) for r in rows)
        self.summary = {"round": ROUND, "snapshotUtc": "2099-12-31 00:01:00.000000", "checkedUntilBefore": "2099-12-30 00:00:00.000000",
                        "checkedUntilCandidate": "2099-12-31 00:00:00.000000", "nextPlaceFrom": 99001, "nextReportFrom": 901, "failedMedia": len(self.failed),
                        "failedShares": 300, "failedIdsNotInSeed": [], "missedFailed": [], "extractingShares": 0, "newFailed": []}

    def path(self, name):
        return os.path.join(self.root, name)

    def load(self, name):
        with open(self.path(name), encoding="utf-8") as f:
            return json.load(f)

    def dump(self, name, value):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False)

    def run_tool(self, *args, ok=True, cwd=None):
        r = subprocess.run([sys.executable, *args], cwd=cwd or self.dm, capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def lock(self, *args, **kw):
        return self.run_tool("batch/round_lock.py", *args, **kw)

    def now(self):
        return self.load("data-migration/batch/round_state.json")

    def read(self, **kw):
        self.dump("data-migration/work/read/ex1231/summary.json", {**self.summary, **kw})
        self.dump("data-migration/work/failed_1231_1/failed.json", {"media": []})

    def after(self):
        last = self.state["lastBatchId"]
        self.dump("after.txt", {"kind": "after", "round": ROUND, "failedMedia": len(self.failed), "failedShares": 300, "failedMediaIds": self.failed,
                                "failedAfterCheckpoint": 0, "sharesAfterCheckpoint": 0, "batch10": 0, "placesWithHours": 1, "placesWithMenus": 1, "googlePlaces": 1, "fixes": {},
                                "batches": [{"id": last + 1, "note": "장소 영업시간과 메뉴", "finished": True, "infoPlaces": 3, "infoHours": 2, "infoMenus": 1, "seedCommit": "abc1234"}]})
        with open(self.path("after.txt"), encoding="utf-8") as f:
            text = "after_json: " + f.read()
        with open(self.path("after.txt"), "w", encoding="utf-8") as f:
            f.write(text)
        return self.path("after.txt")

    def test_끝난_회차_이름으로는_다시_잡지_못한다(self):
        self.assertIn("이미 끝난 회차", self.lock("start", "--round", self.state["lastRound"], "--by", "러키", ok=False))
        self.assertIsNone(self.now()["inProgress"])

    def test_같은_사람이_다시_잡아도_이어서_기록할_값을_지킨다(self):
        self.read()
        self.lock("start", "--round", ROUND, "--by", "클라우드")
        self.lock("save", "--round", ROUND)
        before = self.now()["inProgress"]
        self.lock("start", "--round", ROUND, "--by", "클라우드")
        self.assertEqual(self.now()["inProgress"], before)
        self.assertIn("같은 이름의 회차", self.lock("start", "--round", ROUND, "--by", "러키", ok=False))

    def test_세션이_끊겨_작업_폴더가_없어도_잠금의_값으로_기록한다(self):
        self.read()
        self.dump(f"data-migration/work/seedwork/{ROUND}/round.json", {"linkaudit": {"audit_no": 77}, "placeinfo": {"info_no": 88}})
        self.dump("seed/zones/_linkaudit/wrong_links_20991231.json", {})
        self.dump("seed/zones/_placeinfo/place_info_20991231.json", {})
        self.lock("start", "--round", ROUND, "--by", "클라우드")
        self.lock("save", "--round", ROUND)
        shutil.rmtree(self.path("data-migration/work"))
        out = self.run_tool("batch/make_records.py", "--round", ROUND, "--after", self.after(), "--write-state")
        self.assertIn("잠금에 담아 둔 값", out)
        now = self.now()
        self.assertEqual((now["lastRound"], now["nextPlaceFrom"], now["nextReportFrom"], now["lastAuditNo"], now["lastPlaceInfoNo"], now["inProgress"]),
                         (ROUND, 99001, 901, 77, 88, None))
        self.assertEqual(now["lastBatchId"], self.state["lastBatchId"] + 1)

    def test_작업_폴더도_잠금의_값도_없으면_기록하지_않는다(self):
        self.lock("start", "--round", ROUND, "--by", "클라우드")
        before = self.now()
        self.run_tool("batch/make_records.py", "--round", ROUND, "--after", self.after(), "--write-state", ok=False)
        self.assertEqual(self.now(), before)

    def test_넣을_것이_없는_회차는_기준값만_옮기고_잠금을_푼다(self):
        self.read()
        self.lock("start", "--round", ROUND, "--by", "클라우드")
        self.assertIn("push", self.run_tool("batch/make_records.py", "--round", ROUND, "--nothing-applied", "--write-state"))
        now = self.now()
        self.assertEqual((now["lastRound"], now["nextPlaceFrom"], now["lastBatchId"], now["lastAuditNo"], now["inProgress"]),
                         (ROUND, 99001, self.state["lastBatchId"], self.state["lastAuditNo"], None))
        with open(self.path("README.md"), encoding="utf-8") as f:
            self.assertIn(f"| 마지막 회차 | {ROUND} |", f.read())

    def test_넣을_것이_남았으면_빈_회차로_닫지_않는다(self):
        self.read(failedMedia=len(self.failed) + 1)
        self.lock("start", "--round", ROUND, "--by", "클라우드")
        self.run_tool("batch/make_records.py", "--round", ROUND, "--nothing-applied", "--write-state", ok=False)
        self.assertEqual(self.now()["inProgress"]["round"], ROUND)

    def failed_step(self, *args, **kw):
        return self.run_tool(".claude/skills/data-cleansing/scripts/rds_round.py", "failed", "--round", ROUND, "--operator", "시험", *args, cwd=self.root, **kw)

    def test_추출_중인_공유가_있으면_기준_시각을_옮기지_않는다(self):
        checked = "seed/zones/_review/failed_posts_checked.json"
        before = self.load(checked)
        self.read(extractingShares=2)
        self.assertIn("추출 중인 공유가 2건", self.failed_step(ok=False))
        self.assertEqual(self.load(checked), before)
        self.failed_step("--allow-extracting")
        self.assertEqual(self.load(checked)["checked_until"], self.summary["checkedUntilCandidate"])

    def test_지난_회차가_놓친_실패_게시물이_있으면_멈춘다(self):
        self.read(missedFailed=[123])
        self.assertIn("[123]", self.failed_step("--allow-extracting", ok=False))


class FakeApi:
    def __init__(self):
        self.posts = []

    def post(self, text, **kw):
        self.posts.append((text, kw))


class Stuck(unittest.TestCase):
    def test_남은_잠금만_알린다(self):
        api = FakeApi()
        self.assertFalse(ask_discord.stuck({"inProgress": None}, api))
        self.assertEqual(api.posts, [])
        self.assertTrue(ask_discord.stuck({"inProgress": {"round": ROUND, "by": "클라우드", "startedAt": "2099-12-31T09:00+09:00", "resume": {}}}, api))
        self.assertIn(ROUND, api.posts[0][0])
        self.assertIn("claude.ai/code", api.posts[0][0])
        self.assertEqual(api.posts[0][1], {})   # 사람이 봐야 하므로 알림이 가게 올린다


if __name__ == "__main__":
    unittest.main()
