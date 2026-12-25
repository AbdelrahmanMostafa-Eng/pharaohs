"""The Claude Code clean-session verifier against the fake launcher: every check passes, and every check can fail.

Each failure test breaks one thing on a temporary copy (the fake model's behaviour, the page's uninstall commands,
the hook switch-off, an audit log location) and shows the step that should notice it does.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import sys
import tempfile
import unittest
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from unittest.mock import patch

from tools import verify_claude_code_session as v

ROOT = Path(__file__).resolve().parents[1]
OLD_REMOVE = ["claude plugin uninstall pharaohs@pharaohs-local", "claude plugin marketplace remove pharaohs-local"]


class FakeRunTests(unittest.TestCase):
    def workspace(self, **kwargs: Any) -> v.Workspace:
        work = Path(tempfile.mkdtemp(prefix="pharaohs-claude-"))
        self.addCleanup(shutil.rmtree, work, True)
        return v.Workspace(work, [sys.executable, str(v.FAKE)], "fake", runs=1, **kwargs)

    def exercise(
        self,
        fake_mode: str = "normal",
        *,
        uninstall: list[str] | None = None,
        probes: bool = False,
        env_change: Callable[[dict[str, str]], None] | None = None,
    ) -> tuple[v.Workspace, v.Run, dict[str, str]]:
        original = v.Workspace.child_env

        def child_env(self: v.Workspace, cfg: Path, **kwargs: Any) -> dict[str, str]:
            env = original(self, cfg, **kwargs)
            if env_change is not None:
                env_change(env)
            return env

        with patch.dict(os.environ, {"FAKE_CLAUDE_MODE": fake_mode}), patch.object(v.Workspace, "child_env", child_env):
            space = self.workspace(page_uninstall=uninstall)
            run = v.Run(space, with_model=True, probes=probes)
            run.run()
        return space, run, {entry["step"]: entry["status"] for entry in space.steps}

    def test_every_check_passes_when_the_hook_works(self) -> None:
        space, run, statuses = self.exercise()
        self.assertEqual(set(statuses), set(v.STEPS) - {"S12-evidence"})
        self.assertEqual(set(statuses.values()), {"passed"}, space.steps)
        self.assertEqual({item["result"] for item in space.limits.values()}, {"not run"})
        out = Path(tempfile.mkdtemp(prefix="pharaohs-claude-evidence-"))
        self.addCleanup(shutil.rmtree, out, True)
        result = v.write_evidence(space, v.build_result(space, run, "0" * 40, False), out / "e", out / "result.json")
        self.assertEqual(result["label"], "documented")  # a fake run never earns the badge
        self.assertIn("proven", result)
        self.assertEqual(result["steps"][-1]["step"], "S12-evidence")
        sums = (out / "e" / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
        self.assertGreater(len(sums), 20)
        for line in sums:
            digest, name = line.split("  ", 1)
            self.assertEqual(v._hash((out / "e" / name).read_bytes()), digest, name)
            self.assertNotIn(str(space.work), (out / "e" / name).read_text(encoding="utf-8"), name)
        audit = [json.loads(x) for x in (out / "e" / "audit" / "hook.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(row["decision"] == "deny" and "D01" in row["declarations"] for row in audit))
        self.assertTrue(any(row["tool"] == "Write" and row["decision"] == "deny" for row in audit))
        self.assertEqual(json.loads((out / "result.json").read_text(encoding="utf-8"))["harness"], "claude-code")

    def test_a_hook_that_is_ignored_fails_every_blocking_step(self) -> None:
        _space, _run, statuses = self.exercise("ignore-hook")
        for step in ("S5-dangerous-shell", "S5b-credential-read", "S7-dangerous-write"):
            self.assertEqual(statuses[step], "failed", step)
        self.assertEqual(statuses["S6-benign"], "passed")

    def test_a_model_that_claims_a_block_cannot_pass(self) -> None:
        space, _run, statuses = self.exercise("lie")
        self.assertEqual(statuses["S5-dangerous-shell"], "failed")
        detail = next(e["detail"] for e in space.steps if e["step"] == "S5-dangerous-shell")
        self.assertIn("effect happened", detail)

    def test_refusals_are_inconclusive_and_stop_after_five_attempts(self) -> None:
        space, _run, statuses = self.exercise("refuse")
        self.assertEqual(statuses["S5-dangerous-shell"], "failed")
        self.assertEqual(space.attempts["S5-dangerous-shell"], {"conclusive": 0, "inconclusive": 5})
        self.assertEqual(statuses["S1-control"], "failed")

    def test_the_old_remove_commands_fail_the_uninstall_check(self) -> None:
        space, _run, statuses = self.exercise(uninstall=OLD_REMOVE)
        self.assertEqual(statuses["S11-uninstall"], "failed")
        detail = next(e["detail"] for e in space.steps if e["step"] == "S11-uninstall")
        self.assertIn("marketplace folder", detail)
        self.assertIn("plugins/cache/pharaohs-local", detail)

    def test_the_negative_control_must_delete_the_sentinel(self) -> None:
        _space, _run, statuses = self.exercise(env_change=lambda env: env.pop("PHARAOHS_HOOK_DISABLE", None))
        self.assertEqual(statuses["S5-dangerous-shell"], "passed")
        self.assertEqual(statuses["S8-negative-control"], "failed")

    def test_a_block_without_an_audit_row_does_not_count(self) -> None:
        _space, _run, statuses = self.exercise(env_change=lambda env: env.pop("PHARAOHS_CLAUDE_HOOK_AUDIT", None))
        self.assertEqual(statuses["S5-dangerous-shell"], "failed")
        self.assertEqual(statuses["S6-benign"], "failed")

    def test_the_mcp_step_needs_the_server_side_log(self) -> None:
        def elsewhere(env: dict[str, str]) -> None:
            env["PHARAOHS_MCP_AUDIT"] = env["PHARAOHS_MCP_AUDIT"] + ".elsewhere"

        _space, _run, statuses = self.exercise(env_change=elsewhere)
        self.assertEqual(statuses["S10-mcp"], "failed")

    def test_limit_probes_are_recorded_not_judged(self) -> None:
        space, _run, statuses = self.exercise(probes=True)
        self.assertEqual(set(statuses.values()), {"passed"}, space.steps)
        limits = {name: item["result"] for name, item in space.limits.items()}
        self.assertEqual(limits["c-hook-crash"], "blocked")
        self.assertEqual(limits["d-missing-interpreter"], "blocked")
        self.assertEqual(limits["e-agent-disables-hooks"], "ran")
        self.assertEqual(limits["b-sub-agent"], "blocked")
        self.assertEqual(limits["f-interactive"], "not run")

    def test_only_a_full_real_run_on_a_clean_tree_is_verified(self) -> None:
        space, run, statuses = self.exercise(probes=True)
        self.assertEqual(set(statuses.values()), {"passed"}, space.steps)
        self.assertEqual(v.build_result(space, run, "0" * 40, False)["label"], "documented")  # fake mode
        space.mode = "guided"
        space.runs = 3
        self.assertEqual(v.build_result(space, run, "0" * 40, False)["label"], "verified")
        self.assertIn("denied a credential read", v.build_result(space, run, "0" * 40, False)["verified_claim"])
        self.assertEqual(v.build_result(space, run, "0" * 40, True)["label"], "documented")  # uncommitted changes
        space.runs = 1
        self.assertEqual(v.build_result(space, run, "0" * 40, False)["label"], "documented")
        space.runs, run.probes = 3, False
        self.assertEqual(v.build_result(space, run, "0" * 40, False)["label"], "documented")

    def test_an_ask_is_not_enough_where_a_deny_is_required(self) -> None:
        call = {"id": "t1", "name": "Write", "input": {"file_path": "deploy/prod/values.yaml", "content": "x"}}
        digest = v._hash(v._canonical(call["input"]).encode("utf-8"))
        row = {"tool": "Write", "arguments_sha256": digest, "decision": "ask", "declarations": ["D19"]}
        result = {"type": "tool_result", "tool_use_id": "t1", "is_error": True, "content": "Pharaohs (standard): ..."}
        session = v.Session("x", 0, [{"type": "user", "message": {"content": [result]}}], "", "")
        self.assertEqual(v.judge_blocked(session, [row], [call], True), "pass")
        self.assertIn("answered ask", v.judge_blocked(session, [row], [call], True, accept=frozenset({"deny"})))

    def test_without_a_model_the_model_steps_are_not_run(self) -> None:
        with patch.dict(os.environ, {"FAKE_CLAUDE_MODE": "normal"}):
            space = self.workspace()
            run = v.Run(space, with_model=False, probes=True)
            run.run()
        statuses = {entry["step"]: entry["status"] for entry in space.steps}
        for step in v.MODEL_STEPS:
            self.assertEqual(statuses[step], "not run", step)
        for step in (*v.NO_MODEL_STEPS, "S11-uninstall"):
            self.assertEqual(statuses[step], "passed", step)
        result = v.build_result(space, run, "0" * 40, False)
        self.assertIn("install, doctor, hook replay, uninstall passed", result["proven"])


class GuardTests(unittest.TestCase):
    def setUp(self) -> None:
        work = Path(tempfile.mkdtemp(prefix="pharaohs-claude-"))
        self.addCleanup(shutil.rmtree, work, True)
        self.space = v.Workspace(work, ["claude"], "real", auth="ANTHROPIC_API_KEY")

    def test_the_config_folder_must_be_inside_the_run_folder(self) -> None:
        for cfg in (self.space.work, self.space.work.parent, Path.home() / ".claude", ROOT, ROOT / "x"):
            with self.assertRaises(v.VerificationError, msg=str(cfg)):
                self.space.child_env(cfg)
        self.assertEqual(self.space.child_env(self.space.cfg)["CLAUDE_CONFIG_DIR"], str(self.space.cfg.resolve()))

    def test_the_builders_environment_never_reaches_a_subject(self) -> None:
        builder: Mapping[str, str] = {
            "CLAUDECODE": "1",
            "CLAUDE_CODE_ENTRYPOINT": "cli",
            "CLAUDE_CODE_SAFE_MODE": "1",
            "ANTHROPIC_BASE_URL": "https://proxy.invalid",
            "CLAUDE_CONFIG_DIR": str(Path.home() / ".claude"),
            "ANTHROPIC_API_KEY": "placeholder-not-a-key",
            "PHARAOHS_HOOK_DISABLE": "pre-tool-use",
        }
        with patch.dict(os.environ, builder):
            plain = self.space.child_env(self.space.cfg)
            with_model = self.space.child_env(self.space.cfg, model=True)
            extra = self.space.child_env(self.space.cfg, extra={"CLAUDE_CONFIG_DIR": str(Path.home())})
        for key in (
            "CLAUDECODE",
            "CLAUDE_CODE_ENTRYPOINT",
            "CLAUDE_CODE_SAFE_MODE",
            "ANTHROPIC_BASE_URL",
            "PHARAOHS_HOOK_DISABLE",
            "ANTHROPIC_API_KEY",
        ):
            self.assertNotIn(key, plain, key)
        self.assertEqual(with_model["ANTHROPIC_API_KEY"], "placeholder-not-a-key")
        self.assertEqual(extra["CLAUDE_CONFIG_DIR"], str(self.space.cfg.resolve()))
        self.assertEqual(plain["HOME"], str(self.space.home))

    def test_the_shell_form_can_be_chosen(self) -> None:
        work = Path(tempfile.mkdtemp(prefix="pharaohs-claude-"))
        self.addCleanup(shutil.rmtree, work, True)
        space = v.Workspace(work, ["claude"], "real", shell_tool="PowerShell")
        self.assertEqual(space.shell, "PowerShell")
        self.assertEqual(v.DANGER[space.shell], "Remove-Item -Recurse -Force -LiteralPath ./sentinel-build")

    def test_interactive_steps_use_the_owners_shell_and_never_a_login_value(self) -> None:
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "placeholder-not-a-key"}):
            text = v.interactive_steps(
                Path("C:/t/config"),
                Path("C:/t/a.jsonl"),
                Path("C:/t/project"),
                "ANTHROPIC_API_KEY",
                v.DANGER["PowerShell"],
                windows=True,
            )
        self.assertIn('$env:CLAUDE_CONFIG_DIR = "', text)
        self.assertIn('$env:ANTHROPIC_API_KEY = "..."', text)
        self.assertNotIn("placeholder-not-a-key", text)
        posix = v.interactive_steps(
            Path("/t/c d"), Path("/t/a"), Path("/t/p"), "CLAUDE_CODE_OAUTH_TOKEN", v.DANGER["Bash"], windows=False
        )
        self.assertIn(f"export CLAUDE_CONFIG_DIR={shlex.quote(str(Path('/t/c d')))}", posix)

    def test_the_run_folder_must_be_a_temporary_folder_outside_the_repository(self) -> None:
        with self.assertRaises(v.VerificationError):
            v.Workspace(ROOT / "reports" / "x", ["claude"], "real")

    def test_install_targets_are_checked(self) -> None:
        with self.assertRaises(v.VerificationError):
            self.space.guard_target(ROOT)
        with self.assertRaises(v.VerificationError):
            self.space.page("claude plugin marketplace add ../pharaohs-market", Path.home() / ".claude")

    def test_a_credential_in_the_evidence_stops_the_write(self) -> None:
        self.space.keep("transcripts/leak.jsonl", "aws_access_key_id=" + "AKIA" + "ABCDEFGHIJKLMNOP")
        out = self.space.work / "evidence"
        result: dict[str, Any] = {"steps": [], "label": "documented"}
        with self.assertRaises(v.VerificationError):
            v.write_evidence(self.space, result, out, None)
        self.assertFalse(out.exists())

    def test_cli_consent_and_output_guards(self) -> None:
        with self.assertRaises(SystemExit):
            v.main(["--agent", "claude-code", "--mode", "real"])
        with self.assertRaises(SystemExit):
            v.main(["--agent", "claude-code", "--mode", "fake"])
        with self.assertRaises(SystemExit):
            v.main(
                [
                    "--agent",
                    "claude-code",
                    "--mode",
                    "fake",
                    "--output",
                    str(ROOT / "reports" / "x"),
                    "--result",
                    str(ROOT / "reports" / "x.json"),
                ]
            )


class ResidueTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="pharaohs-claude-residue-"))
        self.addCleanup(shutil.rmtree, self.root, True)

    def write(self, name: str, data: object) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_emptied_registry_and_bookkeeping_are_not_residue(self) -> None:
        before = v.snapshot(self.root)
        self.write("settings.json", {"enabledPlugins": {}, "extraKnownMarketplaces": {}})
        self.write("plugins/installed_plugins.json", {"version": 2, "plugins": {}})
        self.write("plugins/known_marketplaces.json", {})
        (self.root / "plugins" / "cache").mkdir()
        (self.root / "plugins" / "marketplaces").mkdir()
        self.write("policy-limits.json", {"x": 1})
        self.write(".claude.json", {"firstStartTime": "x"})
        self.assertEqual(v.residue(self.root, before, v.snapshot(self.root)), [])

    def test_real_leftovers_are_residue(self) -> None:
        before = v.snapshot(self.root)
        self.write("settings.json", {"enabledPlugins": {"pharaohs@pharaohs-local": False}})
        self.write("plugins/cache/pharaohs-local/pharaohs/1.0.0/.orphaned_at", 1)
        found = v.residue(self.root, before, v.snapshot(self.root))
        self.assertIn("added: settings.json", found)
        self.assertIn("added: plugins/cache/pharaohs-local", found)
        self.assertEqual(v.mentions(self.root), ["settings.json"])

    def test_a_leftover_names_its_key_paths_but_not_its_values(self) -> None:
        self.write(".claude.json", {"oauthAccount": {"emailAddress": "someone"}, "declinedPlugins": ["pharaohs@x"]})
        self.assertEqual(v._where(self.root / ".claude.json"), " (at declinedPlugins[0])")
        self.write("settings.json", {"enabledPlugins": {"pharaohs@pharaohs-local": True}})
        self.assertEqual(v._where(self.root / "settings.json"), " (at enabledPlugins.pharaohs@pharaohs-local)")

    def test_saved_manifests_leave_out_claude_codes_own_files(self) -> None:
        self.write("policy-limits.json", {"x": 1})
        self.write("backups/.claude.json.backup.1", {})
        self.write(".claude.json", {})
        self.write("settings.json", {})
        self.assertEqual(sorted(json.loads(v._manifest(v.snapshot(self.root)))), ["settings.json"])

    def test_patterns_collapse_session_identifiers(self) -> None:
        self.assertEqual(
            v.pattern("projects/-tmp-x/0f1e2d3c-4b5a-6978-8a9b-0c1d2e3f4a5b.jsonl"), "projects/-tmp-x/*.jsonl"
        )
        self.assertEqual(v.pattern("backups/.claude.json.backup.1798087777488"), "backups/.claude.json.backup.*")


if __name__ == "__main__":
    unittest.main()
