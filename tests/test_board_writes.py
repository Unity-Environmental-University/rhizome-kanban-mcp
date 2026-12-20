import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from unittest.mock import patch

from kanban_mcp import mcp_server as server
from kanban_mcp.board import Board


class BoardWrites(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        env = patch.dict(os.environ, RHIZOME_REPO_ROOT=workspace.name)
        env.start()
        self.addCleanup(env.stop)
        server.add_card({"title": "Seed"})

    def titles(self):
        columns = server.list_board({})["board"]["columns"]
        return [card["title"] for cards in columns.values() for card in cards]

    def test_two_writers_preserve_both_acknowledged_adds(self):
        first_ready = threading.Event()
        release = threading.Event()
        second_ready = threading.Event()
        save = Board.save

        def pause_first(board):
            if not first_ready.is_set():
                first_ready.set()
                self.assertTrue(release.wait(10))
            save(board)

        def second_add():
            second_ready.set()
            return server.add_card({"title": "Second"})

        with patch.object(Board, "save", pause_first), ThreadPoolExecutor(2) as pool:
            first = pool.submit(server.add_card, {"title": "First"})
            try:
                self.assertTrue(first_ready.wait(10))
                second = pool.submit(second_add)
                self.assertTrue(second_ready.wait(10))
                # A blocked writer must leave the old snapshot readable.
                self.assertFalse(wait([second], timeout=0.4).done)
                self.assertEqual(self.titles(), ["Seed"])
            finally:
                release.set()
            self.assertEqual(first.result()["card"]["title"], "First")
            self.assertEqual(second.result()["card"]["title"], "Second")
        self.assertCountEqual(self.titles(), ["Seed", "First", "Second"])

    def test_failed_replacement_preserves_previous_json_and_allows_retry(self):
        board_path = server.board_path()
        original = board_path.read_bytes()
        with patch.object(Path, "replace", side_effect=OSError("simulated write failure")):
            with self.assertRaises(OSError):
                server.add_card({"title": "Attempt"})
        self.assertEqual(board_path.read_bytes(), original)
        server.add_card({"title": "Retry"})
        self.assertCountEqual(self.titles(), ["Seed", "Retry"])


if __name__ == "__main__":
    unittest.main()
