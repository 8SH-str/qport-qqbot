import hmac
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from app import serve
from engine import Engine


def event(**changes):
    return dict({"post_type": "message", "message_type": "group", "group_id": 10,
                 "user_id": 1, "self_id": 9, "message_id": 100, "message": "/help"}, **changes)


class Commands(unittest.TestCase):
    def test_multiline_poll(self):
        run = self.bot.run
        result = run("/poll new City\r\nNew York\r\n\r\nHong Kong", "a", "g")
        self.assertIn("2. Hong Kong", result)
        self.assertIn("1. New York · 1 票", run("/poll 1", "b", "g"))
        self.assertIn("需要主题", run("/投票 新建 城市|北京||上海", "a", "other"))

    def test_active_voter_count(self):
        run = self.bot.run
        self.assertIn("参与人数：0 人", run("/poll new Lunch|A|B", "a", "g"))
        run("/poll 1", "a", "g")
        self.assertIn("参与人数：1 人", run("/投票 2", "a", "g"))
        self.assertIn("参与人数：2 人", run("/poll 1", "b", "g"))
        run("/poll undo", "a", "g")
        self.assertIn("参与人数：1 人", run("/poll end", "a", "g"))

    def test_my_vote_tracks_changes_and_respects_room_and_user(self):
        run = self.bot.run
        run("/poll new lunch|A|B", "a", "g")
        run("/poll 1", "a", "g")
        self.assertEqual(run("/投票 我的", "a", "g"), "你的选择：1. A")
        self.assertIn("还没有投票", run("/poll mine", "b", "g"))
        self.assertIn("没有投票", run("/poll mine", "a", "elsewhere"))
        run("/poll 2", "a", "g")
        self.assertEqual(run("/poll MINE", "a", "g"), "你的选择：2. B")
        run("/poll undo", "a", "g")
        self.assertIn("还没有投票", run("/投票 我的", "a", "g"))

    def test_pick_pasted_lines(self):
        run = self.bot.run
        for sep in ("\n", "\r\n"):
            self.assertIn(run("/抽选 New York" + sep + "  " + sep + "Hong Kong", "a", "g"),
                          ["就选「New York」吧！", "就选「Hong Kong」吧！"])
        self.assertIn("不能为空", run("/pick A|\n|B", "a", "g"))

    def test_multiword_pick(self):
        run = self.bot.run
        for sep in ("|", "｜"):
            self.assertIn(run("/抽选 New York " + sep + " Hong Kong", "a", "g"),
                          ["就选「New York」吧！", "就选「Hong Kong」吧！"])
        self.assertIn("不能为空", run("/pick A||B", "a", "g"))
        self.assertIn(run("/pick A B", "a", "g"), ["就选「A」吧！", "就选「B」吧！"])

    def setUp(self):
        self.bot = Engine()
        self.addCleanup(self.bot.db.close)

    def test_undo_only_own_vote(self):
        run = self.bot.run
        run("/poll new lunch|A|B", "a", "g")
        for voter in ("a", "b"):
            run("/poll 1", voter, "g")
        self.assertIn("A · 1 票", run("/投票 撤票", "b", "g"))
        self.assertIn("还没有投票", run("/poll undo", "b", "g"))
        self.assertIn("A · 0 票", run("/poll UNDO", "a", "g"))

    def test_chinese_aliases(self):
        run = self.bot.run
        self.assertIn("/投票", run("/帮助", "a", "g"))
        self.assertIn(run("/抽选 甲 乙", "a", "g"), ["就选「甲」吧！", "就选「乙」吧！"])
        run("／投票　新建　午餐｜面｜饭", "a", "g")
        self.assertIn("饭 · 1 票", run("/投票 ２", "b", "g"))
        self.assertIn("已结束", run("/poll end", "a", "g"))

    def test_alias_toggle(self):
        self.bot.toggle("poll", False)
        self.assertNotIn("/投票", self.bot.run("/帮助", "a", "g"))
        self.assertIsNone(self.bot.run("/投票 新建 A|B|C", "a", "g"))

    def test_english_poll(self):
        self.assertIn("Tea", self.bot.run("/poll new Drinks | Tea | Coffee", "a", "g"))
        self.assertIn("已结束", self.bot.run("/投票 结束", "a", "g"))

    def test_final_leaders(self):
        run = self.bot.run
        for ballot, expected in [([], "无人投票"), ([2], "最高票（1 票）：B"),
                                 ([2, 1], "并列最高票（1 票）：A、B")]:
            run("/poll new lunch|A|B|C", "owner", "g")
            for i, vote in enumerate(ballot):
                run(f"/poll {vote}", str(i), "g")
            self.assertIn(expected, run("/poll end", "owner", "g").splitlines())

    def test_poll(self):
        run = self.bot.run
        run("/poll 新建 今天 | 饭 | 面", "a", "group")
        run("/poll 1", "b", "group")
        result = run("/poll 2", "b", "group")
        self.assertIn("饭 · 0 票", result)
        self.assertIn("面 · 1 票", result)
        self.assertIn("只有发起人", run("/poll 结束", "b", "group"))
        self.assertIn("没有投票", run("/poll", "a", "other"))
        self.assertIn("已结束", run("/poll 结束", "a", "group"))
        self.assertIn("没有投票", run("/poll", "a", "group"))

    def test_persistent_toggle(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.sqlite"
            bot = Engine(path)
            bot.toggle("pick", False)
            bot.db.close()
            bot = Engine(path)
            try:
                self.assertNotIn("/pick", bot.run("/help", "a", "room"))
                self.assertIsNone(bot.run("/pick A B", "a", "room"))
            finally:
                bot.db.close()

    def test_segments(self):
        msg = [{"type": "text", "data": {"text": "/help"}}]
        self.assertIn("/poll", self.bot.event(event(message=msg))["reply"])
        self.assertEqual({}, self.bot.event(event(message_id=2, message=msg+[{"type":"image"}])))

    def test_ignore(self):
        for e in [event(user_id=9), event(message="hi"), event(post_type="notice"), {}]:
            self.assertEqual({}, self.bot.event(e))

    def test_duplicate(self):
        self.assertTrue(self.bot.event(event()))
        self.assertFalse(self.bot.event(event()))
        self.assertTrue(self.bot.event(event(group_id=11)))

    def test_rollback(self):
        def broken(ctx, args):
            ctx.state["bad"] = True
            raise RuntimeError()
        self.bot.plugins["help"].handle = broken
        self.assertIn("失败", self.bot.event(event())["reply"])
        self.assertIsNone(self.bot.db.execute("SELECT * FROM seen").fetchone())
        self.assertIsNone(self.bot.db.execute("SELECT * FROM storage").fetchone())


class HTTP(unittest.TestCase):
    def setUp(self):
        self.server = serve(0, ":memory:", "test-only")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.live.db.close)
        self.addCleanup(self.server.demo.db.close)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self, path, data, headers):
        conn = HTTPConnection(self.server.address, timeout=3)
        conn.request("POST", path, data, headers)
        r = conn.getresponse()
        result = r.status, json.loads(r.read())
        conn.close()
        return result

    def test_signed(self):
        data = json.dumps(event(message_type="private")).encode()
        self.assertEqual(403, self.post("/onebot", data, {})[0])
        headers = {"X-Signature":"sha1="+hmac.digest(self.server.secret,data,"sha1").hex()}
        self.assertEqual(403, self.post("/onebot", data+b" ", headers)[0])
        self.assertTrue(self.post("/onebot", data, headers)[1]["auto_escape"])
        self.server.secret = b""
        self.assertEqual(403, self.post("/onebot", data, headers)[0])

    def test_admin(self):
        headers = {"Origin":"http://"+self.server.address}
        self.assertEqual(403, self.post("/status", b"{}", headers)[0])
        headers["Authorization"] = "Bearer "+self.server.token
        data = json.dumps({"text":"/poll 新建 Test | A | B","user":"A"})
        self.assertIn("Test", self.post("/try", data, headers)[1]["reply"])
        self.assertIn("没有投票", self.server.live.run("/poll","A","demo"))
        headers["Origin"] = "https://example.org"
        self.assertEqual(403, self.post("/status", b"{}", headers)[0])
