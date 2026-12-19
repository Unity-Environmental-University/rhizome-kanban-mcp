import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kanban_mcp.mcp_server import import_flight, list_board


class FlightImportTests(unittest.TestCase):
    def test_step_numbers_are_local_to_each_plan(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"RHIZOME_REPO_ROOT": root}):
            plans = Path(root) / ".rhizome" / "flight_plans"
            plans.mkdir(parents=True)
            for plan_id in ("fp-1", "fp-2"):
                (plans / "active.json").write_text(json.dumps({"id": plan_id}), encoding="utf-8")
                plan = {
                    "id": plan_id,
                    "steps": [
                        {"id": 1, "title": f"Prepare {plan_id}", "status": "pending"},
                        {"id": 2, "title": "Finished", "status": "done"},
                    ],
                }
                (plans / f"{plan_id}.json").write_text(json.dumps(plan), encoding="utf-8")

                self.assertEqual(import_flight({}), {"created": 1})
                self.assertEqual(import_flight({}), {"created": 0})

            cards = list_board({})["board"]["columns"]["Backlog"]
            self.assertEqual([card["title"] for card in cards], ["Prepare fp-1", "Prepare fp-2"])
