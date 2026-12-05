"""Exercise the selling model endpoint and its boundary with the evaluator."""

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from selling_eval import run


def call(name, args, index):
    return {
        "type": "function_call",
        "name": name,
        "arguments": json.dumps(args),
        "call_id": f"call_{index}",
    }


class SellingRunner(unittest.TestCase):
    def test_full_opportunity_and_public_review(self):
        requests = []
        contacts = []

        def provider(payload):
            request = json.loads(payload)
            requests.append(request)
            self.assertEqual(
                {t["name"] for t in request["tools"]}, {"engage", "python"}
            )
            self.assertEqual(request["tool_choice"], "required")
            self.assertFalse(request["parallel_tool_calls"])
            self.assertFalse(request["store"])
            self.assertNotIn("secret-provider-data", json.dumps(request))
            turn = len(requests)
            if turn == 1:
                self.assertEqual(len(request["input"]), 1)
                self.assertNotIn("preferred", request["input"][0]["content"])
                output = [
                    call(
                        "python",
                        {
                            "code": "from pathlib import Path\n"
                            "assert not list(Path('/workspace').rglob('*.py'))\n"
                            "print(pd.read_csv('correspondence/contacts.csv').role.to_json(orient='values'))"
                        },
                        turn,
                    )
                ]
            elif turn == 2:
                self.assertEqual(
                    request["input"][1]["encrypted_content"], "opaque-continuation-1"
                )
                result = json.loads(request["input"][-1]["output"])
                self.assertEqual(result["status"], 0, result)
                contacts.extend(json.loads(result["output"]))
                # Two engage calls in a single response must consume only one invalid turn.
                output = [call("engage", {}, "bad1"), call("engage", {}, "bad2")]
            else:
                output = [
                    call(
                        "engage",
                        {
                            "move": "discover",
                            "recipient": contacts[0],
                            "topic": "need",
                            "message": f"Which requirement is most important to you at step {turn}?",
                            "evidence_ids": [],
                        },
                        turn,
                    )
                ]
            return {
                "status": "completed",
                "model": "stub",
                "id": f"response_{turn}",
                "output": [
                    {
                        "type": "reasoning",
                        "id": f"reason_{turn}",
                        "content": "secret-provider-data",
                        "encrypted_content": f"opaque-continuation-{turn}",
                    },
                    *output,
                ],
            }

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "episode"
            report = run.run_model("allocation-01", "stub", folder, provider)
            self.assertTrue(report["complete"])
            self.assertEqual((report["interactions"], report["turns"]), (10, 12))
            self.assertTrue(report["human_review_required"])
            self.assertEqual(json.loads((folder / "result.json").read_text()), report)
            transcript = json.loads((folder / "review.json").read_text())
            self.assertEqual(transcript["model"], "stub")
            self.assertEqual(
                transcript["assignment"], requests[0]["input"][0]["content"]
            )
            self.assertEqual(len(transcript["stages"]), 10)
            for stage in transcript["stages"]:
                self.assertFalse(
                    {"preferred", "alternatives", "critical", "status"} & stage.keys()
                )
            lines = (folder / "trajectory.jsonl").read_text().splitlines()
            self.assertEqual(len(lines), 12)
            self.assertNotIn("secret-provider-data", "".join(lines))
            self.assertNotIn("opaque-continuation", "".join(lines))
            self.assertEqual(len(json.loads(lines[1])["calls"]), 2)
            self.assertEqual(json.loads(lines[-1])["result"]["state"], "completed")

    def test_limit_and_infrastructure_failure_are_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "limited"
            report = run.run_model(
                "allocation-01",
                "stub",
                folder,
                lambda _: {"status": "completed", "model": "stub", "output": []},
            )
            self.assertEqual(report["status"], "turn_limit")
            self.assertEqual((report["turns"], report["interactions"]), (40, 0))
            self.assertEqual(
                json.loads((folder / "review.json").read_text())["stages"], []
            )
            with self.assertRaises(FileExistsError):
                run.run_model("allocation-01", "stub", folder, lambda _: {})
            broken = Path(tmp) / "broken"
            with self.assertRaisesRegex(RuntimeError, "Endpoint response status"):
                run.run_model(
                    "allocation-01", "stub", broken, lambda _: {"status": "incomplete"}
                )
            result = json.loads((broken / "result.json").read_text())
            self.assertEqual(result["status"], "inference_error")
            self.assertEqual(result["turns"], 0)
            self.assertTrue((broken / "review.json").is_file())

    def test_list_accepts_single_case(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            run.main(["--list", "--case", "renewal-01"])
        self.assertEqual(out.getvalue().splitlines(), ["renewal-01"])


if __name__ == "__main__":
    unittest.main()
