import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class StdioTests(unittest.TestCase):
    def session(self, messages):
        payload = "\n".join(json.dumps({"jsonrpc": "2.0", **m}) for m in messages)
        with TemporaryDirectory() as root:
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve().parents[1] / "bin" / "kanban-mcp")],
                cwd=root, env={"RHIZOME_REPO_ROOT": root},
                input=payload, text=True, capture_output=True, check=True, timeout=30,
            )
        return [json.loads(line) for line in proc.stdout.splitlines()]

    def test_mcp_session(self):
        replies = self.session([
            {"id": 0, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"method": "notifications/initialized"},
            {"id": 1, "method": "ping"},
            {"id": 2, "method": "tools/list"},
            {"id": 3, "method": "tools/call", "params": {"name": "kanban.list_board"}},
        ])
        self.assertEqual([r["id"] for r in replies], [0, 1, 2, 3])
        init, ping, listing, call = [r["result"] for r in replies]
        self.assertEqual(init["protocolVersion"], "2024-11-05")
        self.assertIn("tools", init["capabilities"])
        self.assertEqual(ping, {})
        tools = {t["name"]: t["inputSchema"] for t in listing["tools"]}
        self.assertEqual(tools["kanban.add_card"]["required"], ["title"])
        self.assertIn("summary", json.loads(call["content"][0]["text"]))

    def test_rhizome_one_shot_clients_keep_their_original_results(self):
        listing, = self.session([{"id": 1, "method": "tools/list"}])
        self.assertIn("parameters", listing["result"]["kanban.list_board"])
        call, = self.session([{"id": 2, "method": "tools/call", "params": {"name": "kanban.list_board"}}])
        self.assertIn("summary", call["result"])
