import json
import sys
import time
from unittest import TestCase
from unittest.mock import Mock, patch

from engine import MODEL, MODELS, Claude, ClaudeError, Declined, plan_environment

PLAN = json.dumps({"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "max"})


def reply(text="A summary.", **extra):
    return json.dumps({"is_error": False, "result": text, "modelUsage": {MODEL: {}}} | extra), ""


class Connection(TestCase):
    def setUp(self):
        self.enterContext(patch("engine.time.sleep"))
        self.enterContext(patch("engine.program", return_value="claude.exe"))
        self.log = []
        self.ai = Claude(self.log.append)
        self.ai.run = Mock()

    def test_plan_sign_in_is_required(self):
        self.ai.run.return_value = (PLAN, "")
        with self.ai:
            pass
        for status, message in (('{"loggedIn": false}', "signed out"), ("", "signed out"),
                                ('{"loggedIn": true, "authMethod": "console"}', "pay-per-use")):
            self.ai.run.return_value = (status, "")
            with self.subTest(status=status), self.assertRaisesRegex(ClaudeError, message):
                self.ai.__enter__()

    def test_api_keys_never_replace_the_plan(self):
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "x", "ANTHROPIC_BASE_URL": "x",
                                       "CLAUDE_CODE_USE_BEDROCK": "1", "CLAUDE_CONFIG_DIR": "keep"}):
            env = plan_environment()
        self.assertEqual("keep", env["CLAUDE_CONFIG_DIR"])
        self.assertFalse([k for k in env if k.startswith(("ANTHROPIC_", "CLAUDE_CODE_USE_"))])

    def test_answer_uses_the_chosen_model_without_tools(self):
        self.ai.run.return_value = reply()
        self.assertEqual("A summary.", self.ai.ask("Summarize.", "Book"))
        args, text, _ = self.ai.run.call_args.args
        self.assertEqual(MODEL, args[args.index("--model")+1])
        self.assertEqual("", args[args.index("--tools")+1])
        self.assertIn("Book", text)
        self.assertNotIn("Book", " ".join(args))

    def test_every_offered_model_is_requested_and_checked(self):
        for model in MODELS:
            ai = Claude(self.log.append, model=model)
            ai.run = Mock(return_value=reply(modelUsage={model: {}}))
            self.assertEqual("A summary.", ai.ask("Summarize.", "Book"))
            args = ai.run.call_args.args[0]
            self.assertEqual(model, args[args.index("--model")+1])
            ai.run.return_value = reply(modelUsage={"claude-other": {}})
            with self.assertRaisesRegex(ClaudeError, "different model"):
                ai.ask("Summarize.", "Book")

    def test_page_picture_travels_through_standard_input(self):
        lines = [json.dumps({"type": "system"}), json.dumps({"type": "result"} | json.loads(reply("Words")[0]))]
        self.ai.run.return_value = "\n".join(lines), ""
        self.assertEqual("Words", self.ai.ask("Read.", "", "low", b"jpeg"))
        args, message, _ = self.ai.run.call_args.args
        self.assertEqual("stream-json", args[args.index("--input-format")+1])
        self.assertEqual("", args[args.index("--tools")+1])
        self.assertEqual("anBlZw==", json.loads(message)["message"]["content"][0]["source"]["data"])

    def test_blocked_page_is_not_asked_again(self):
        self.ai.run.return_value = reply("Output blocked by content filtering policy", is_error=True)
        with self.assertRaises(Declined):
            self.ai.ask("Read.", "", "low", b"jpeg")
        self.ai.run.assert_called_once()

    def test_another_model_is_refused(self):
        self.ai.run.return_value = reply(modelUsage={"claude-haiku-5-5": {}})
        with self.assertRaisesRegex(ClaudeError, "different model"):
            self.ai.ask("Summarize.", "Book")

    def test_plan_limit_stops_at_once_and_says_when(self):
        self.ai.run.return_value = reply("You've hit your limit · resets 3pm", is_error=True)
        with self.assertRaisesRegex(ClaudeError, "limit is reached.*resets 3pm"):
            self.ai.ask("Summarize.", "Book")
        self.ai.run.assert_called_once()

    def test_one_retry_then_a_plain_message_without_book_text(self):
        self.ai.run.side_effect = [("", "crash"), reply()]
        self.assertEqual("A summary.", self.ai.ask("Summarize.", "Book"))
        self.ai.run.side_effect = [("", "Secret book line")] * 2
        with self.assertRaises(ClaudeError) as caught:
            self.ai.ask("Summarize.", "Book")
        self.assertNotIn("Secret", str(caught.exception) + " ".join(self.log))


class Process(TestCase):
    def test_text_round_trip_and_pause_stops_a_running_request(self):
        ai = Claude(Mock())
        ai.exe = sys.executable
        out, _ = ai.run(["-X", "utf8", "-c", "import sys; print(sys.stdin.read())"], "café " * 30000, 60)
        self.assertEqual("café " * 30000, out.rstrip("\n"))

        class Stop(Exception):
            pass
        ai.check = Mock(side_effect=Stop)
        started = time.monotonic()
        with self.assertRaises(Stop):
            ai.run(["-c", "import time; time.sleep(60)"], "", 60)
        self.assertLess(time.monotonic() - started, 20)
        self.assertEqual(set(), ai.running)
