import unittest
from uuid import uuid4

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from group_finder import register_groups


class GroupTests(unittest.TestCase):
    def test_public_only(self):
        app = FastAPI()
        register_groups(app)
        requests = []
        group = dict(id=str(uuid4()), title="Pine", type="puff-run", status="open",
                     member_count=2, max_players=6, region="na", join_mode="approval",
                     visibility="visible", last_activity_at=123, host_user_id="private",
                     join_link="private", options={"field": "pine-tree", "requirements": [
                         {"kind": "mask", "any_of": ["diamond", "https://private"], "note": "private"},
                         {"kind": "hive_level", "min": 16, "level": "preferred"}]})

        def board(request):
            requests.append(request)
            self.assertEqual(request.url.host, "groups.beeswarm.live")
            if "cursor" in request.url.params:
                return httpx.Response(200, json={"groups": [
                    {"group": group}, {"group": dict(group, id=str(uuid4()), visibility="hidden")},
                    {"group": dict(group, id=str(uuid4()), status="closed")},
                ]})
            return httpx.Response(200, json={"groups": [{"group": group}, {}], "next_cursor": "more"})

        app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(board))
        with TestClient(app) as client:
            result = client.get("/groups").json()
            self.assertEqual(len(result["groups"]), 1)
            self.assertNotIn("private", str(result))
            self.assertEqual(result["groups"][0]["slots"][0]["field"], "pine-tree")
            rules = result["groups"][0]["rules"]
            self.assertEqual(rules[0]["choices"], ["diamond"])
            self.assertEqual(rules[1]["minimum"], 16)
            self.assertTrue(rules[1]["preferred"])
            self.assertTrue(result["groups"][0]["approval"])
            self.assertEqual(client.get("/groups").json(), result)
            self.assertEqual(client.get("/groups?board=unknown").status_code, 422)
            self.assertEqual(len(requests), 2)
