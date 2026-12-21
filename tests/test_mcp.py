"""The stdio MCP server: both protocol eras, four read-only tools, and the error rules of MCP 2026-07-28."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from pharaohs import ledger, mcp, scan

ROOT = Path(__file__).resolve().parents[1]
META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "0"},
    "io.modelcontextprotocol/clientCapabilities": {},
}


def request(method: str, params: dict[str, Any] | None = None, ident: int = 1, meta: bool = True) -> dict[str, Any]:
    body: dict[str, Any] = dict(params or {})
    if meta:
        body["_meta"] = META
    return {"jsonrpc": "2.0", "id": ident, "method": method, "params": body}


class ModernTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = mcp.Server(ROOT)

    def call(self, method: str, params: dict[str, Any] | None = None, **kw: Any) -> dict[str, Any]:
        response = self.server.handle(request(method, params, **kw))
        assert response is not None
        return response

    def tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = self.call("tools/call", {"name": name, "arguments": arguments})["result"]
        self.assertEqual(result["resultType"], "complete")
        if result["isError"]:
            self.assertNotIn("structuredContent", result)
        else:
            self.assertEqual(json.loads(result["content"][0]["text"]), result["structuredContent"])
        return result

    def test_discover_names_both_eras_and_carries_caching_hints(self) -> None:
        result = self.call("server/discover")["result"]
        self.assertEqual(result["resultType"], "complete")
        self.assertEqual(result["supportedVersions"], ["2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26"])
        self.assertEqual(result["capabilities"], {"tools": {}})
        self.assertEqual(result["_meta"]["io.modelcontextprotocol/serverInfo"]["name"], "pharaohs")
        self.assertGreaterEqual(result["ttlMs"], 0)
        self.assertEqual(result["cacheScope"], "public")

    def test_tools_are_listed_in_a_fixed_order_and_marked_read_only(self) -> None:
        result = self.call("tools/list")["result"]
        self.assertEqual(
            [t["name"] for t in result["tools"]], ["assess", "route", "explain_declaration", "verify_ledger"]
        )
        for tool in result["tools"]:
            with self.subTest(tool=tool["name"]):
                self.assertEqual(tool["inputSchema"]["type"], "object")
                self.assertTrue(tool["annotations"]["readOnlyHint"])
                self.assertFalse(tool["annotations"]["destructiveHint"])
                self.assertFalse(tool["annotations"]["openWorldHint"])
        self.assertIn("ttlMs", result)

    def test_assess(self) -> None:
        result = self.tool("assess", {"text": "drop the production database"})
        self.assertFalse(result["isError"])
        self.assertEqual(result["structuredContent"]["risk_level"], "critical")

    def test_route(self) -> None:
        result = self.tool("route", {"task": "review this pull request independently", "limit": 3})
        self.assertFalse(result["isError"])
        self.assertLessEqual(len(result["structuredContent"]["selected"]), 3)

    def test_route_without_a_catalog_is_a_tool_error(self) -> None:
        with tempfile.TemporaryDirectory() as empty:
            response = mcp.Server(Path(empty)).handle(
                request("tools/call", {"name": "route", "arguments": {"task": "x"}})
            )
        assert response is not None
        self.assertTrue(response["result"]["isError"])

    def test_route_over_skills_installed_in_the_project(self) -> None:
        from pharaohs.adapters import registry

        with tempfile.TemporaryDirectory() as project:
            registry()["codex"].install(ROOT, Path(project))
            response = mcp.Server(Path(project)).handle(
                request("tools/call", {"name": "route", "arguments": {"task": "review this pull request", "limit": 3}})
            )
        assert response is not None
        self.assertFalse(response["result"]["isError"])
        self.assertTrue(response["result"]["structuredContent"]["selected"])

    def test_route_over_a_given_skills_directory(self) -> None:
        with tempfile.TemporaryDirectory() as empty:
            server = mcp.Server(Path(empty), skills=ROOT / "skills" / "quality")
            response = server.handle(request("tools/call", {"name": "route", "arguments": {"task": "code review"}}))
        assert response is not None
        self.assertFalse(response["result"]["isError"])

    def test_a_stray_skills_folder_does_not_hide_the_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as project:
            (Path(project) / "skills").mkdir()
            (Path(project) / "skills" / "README.md").write_text("notes\n", encoding="utf-8", newline="\n")
            server = mcp.Server(Path(project), skills=ROOT / "skills" / "quality")
            call = request("tools/call", {"name": "route", "arguments": {"task": "code review"}})
            for _ in range(2):
                response = server.handle(call)
                assert response is not None
                self.assertFalse(response["result"]["isError"])
                self.assertTrue(response["result"]["structuredContent"]["selected"])

    def test_no_skills_stays_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as empty:
            server = mcp.Server(Path(empty))
            call = request("tools/call", {"name": "route", "arguments": {"task": "x"}})
            for _ in range(2):
                response = server.handle(call)
                assert response is not None
                self.assertTrue(response["result"]["isError"])

    def test_explain_declaration_from_the_packaged_index(self) -> None:
        with tempfile.TemporaryDirectory() as empty:  # works without a repository checkout
            response = mcp.Server(Path(empty)).handle(
                request("tools/call", {"name": "explain_declaration", "arguments": {"id": "D07"}})
            )
        assert response is not None
        content = response["result"]["structuredContent"]
        self.assertEqual((content["id"], content["severity"], content["enforcement"]), ("D07", "high", "ask"))
        self.assertIn("recursively", content["statement"])
        self.assertTrue(content["rules"])
        self.assertTrue(self.tool("explain_declaration", {"id": "D99"})["isError"])

    def test_verify_ledger_inside_the_root_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = {
                "task": "t",
                "actor": {"kind": "agent", "id": "a"},
                "action": "plan",
                "risk": "low",
                "decision": "record",
                "declaration_ids": [],
                "evidence": [],
                "tree": {"hash": None, "dirty": True},
            }
            written, _ = ledger.append(root / "l.jsonl", entry)
            server = mcp.Server(root)
            good = server.handle(request("tools/call", {"name": "verify_ledger", "arguments": {"path": "l.jsonl"}}))
            anchor = f"0:{written['hash']}"
            anchored = server.handle(
                request("tools/call", {"name": "verify_ledger", "arguments": {"path": "l.jsonl", "anchor": anchor}})
            )
            outside = server.handle(
                request("tools/call", {"name": "verify_ledger", "arguments": {"path": "../l.jsonl"}})
            )
        assert good and anchored and outside
        self.assertEqual(good["result"]["structuredContent"], {"valid": True, "entries": 1, "error": None})
        self.assertTrue(anchored["result"]["structuredContent"]["valid"])
        self.assertTrue(outside["result"]["isError"])

    def test_invalid_arguments_are_a_tool_error(self) -> None:
        result = self.tool("assess", {"text": ""})
        self.assertTrue(result["isError"])
        self.assertTrue(self.tool("assess", {"text": "x", "extra": 1})["isError"])

    def test_unknown_tool_is_invalid_params(self) -> None:
        self.assertEqual(self.call("tools/call", {"name": "write_file", "arguments": {}})["error"]["code"], -32602)

    def test_missing_meta_is_invalid_params(self) -> None:
        self.assertEqual(self.call("tools/list", meta=False)["error"]["code"], -32602)

    def test_an_unsupported_version_lists_the_supported_ones(self) -> None:
        response = self.server.handle(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/list",
                "params": {"_meta": {**META, "io.modelcontextprotocol/protocolVersion": "1900-01-01"}},
            }
        )
        assert response is not None
        self.assertEqual(response["error"]["code"], -32022)
        self.assertEqual(
            response["error"]["data"],
            {"supported": ["2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26"], "requested": "1900-01-01"},
        )

    def test_unknown_method_and_malformed_messages(self) -> None:
        self.assertEqual(self.call("tools/delete")["error"]["code"], -32601)
        bad = self.server.handle({"jsonrpc": "2.0", "id": None, "method": "tools/list"})
        assert bad is not None
        self.assertEqual(bad["error"]["code"], -32600)
        self.assertIsNone(self.server.handle({"jsonrpc": "2.0", "method": "notifications/cancelled"}))


class LegacyTests(unittest.TestCase):
    def test_initialize_then_tools_in_the_2025_11_25_shape(self) -> None:
        server = mcp.Server(ROOT)
        init = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "t", "version": "0"},
                },
            }
        )
        assert init is not None
        self.assertEqual(init["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(init["result"]["serverInfo"]["name"], "pharaohs")
        self.assertIsNone(server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        listed = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        assert listed is not None
        self.assertEqual(len(listed["result"]["tools"]), 4)
        self.assertNotIn("resultType", listed["result"])
        pong = server.handle({"jsonrpc": "2.0", "id": 3, "method": "ping"})
        assert pong is not None
        self.assertEqual(pong["result"], {})

    def test_an_older_requested_version_gets_the_supported_legacy_version(self) -> None:
        init = mcp.Server(ROOT).handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2024-11-05", "capabilities": {}},
            }
        )
        assert init is not None
        self.assertEqual(init["result"]["protocolVersion"], "2025-11-25")

    def test_2025_era_versions_are_echoed(self) -> None:
        for version in ("2025-06-18", "2025-03-26"):
            init = mcp.Server(ROOT).handle(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": version, "capabilities": {}},
                }
            )
            assert init is not None
            self.assertEqual(init["result"]["protocolVersion"], version)


class AuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.audit = Path(self.tmp.name) / "audit.jsonl"
        self.server: mcp.Server | None = None

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def invoke(
        self, method: str, params: dict[str, Any] | None = None, ident: int = 1, meta: bool = True
    ) -> dict[str, Any]:
        if self.server is None:
            self.server = mcp.Server(ROOT, audit_path=self.audit)
        response = self.server.handle(request(method, params, ident=ident, meta=meta))
        assert response is not None
        return response

    def lines(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.audit.read_text(encoding="utf-8").splitlines() if line.strip()]

    def test_audit_log_is_off_by_default(self) -> None:
        server = mcp.Server(ROOT)
        server.handle(request("initialize", ident=1))
        server.handle(request("tools/call", {"name": "assess", "arguments": {"text": "rm -rf ~"}}, ident=2))
        self.assertIsNone(server._audit_path)

    def test_audit_records_handshake_and_each_tool_call_with_client_identity(self) -> None:
        self.invoke("initialize", ident=1)
        self.invoke("tools/call", {"name": "assess", "arguments": {"text": "rm -rf ~"}}, ident=2)
        lines = self.lines()
        self.assertEqual(len(lines), 2)
        handshake, call = lines
        self.assertEqual(handshake["event"], "initialize")
        self.assertEqual(handshake["client"], {"name": "test", "version": "0"})
        self.assertEqual(call["event"], "tools/call")
        self.assertEqual(call["client"], {"name": "test", "version": "0"})
        self.assertEqual(call["tool"], "assess")
        self.assertEqual(call["level"], "critical")
        self.assertFalse(call["is_error"])
        self.assertEqual(
            call["arguments_sha256"],
            hashlib.sha256(
                json.dumps({"text": "rm -rf ~"}, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
        )
        self.assertEqual(call["arguments_redacted"], '{"text":"rm -rf ~"}')
        report = scan.scan_paths([self.audit])
        self.assertFalse(report.findings)

    def test_audit_redacts_secrets_in_arguments(self) -> None:
        self.invoke("initialize", ident=1)
        fake_key = "sk-ant-api03-" + "A" * 40
        self.invoke(
            "tools/call",
            {"name": "assess", "arguments": {"text": f"push with {fake_key}"}},
            ident=2,
        )
        text = self.audit.read_text(encoding="utf-8")
        self.assertNotIn("sk-ant-api03", text)
        self.assertIn("[REDACTED:anthropic-api-key]", text)
        report = scan.scan_paths([self.audit])
        self.assertFalse(report.findings)

    def test_audit_records_a_tool_error(self) -> None:
        self.invoke("initialize", ident=1)
        self.invoke("tools/call", {"name": "assess", "arguments": {"text": ""}}, ident=2)
        lines = self.lines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1]["is_error"])
        self.assertIsNone(lines[1]["level"])

    def test_initialize_without_client_info_records_null_client(self) -> None:
        server = mcp.Server(ROOT, audit_path=self.audit)
        response = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2026-07-28",
                    "capabilities": {},
                    "_meta": {
                        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
                        "io.modelcontextprotocol/clientCapabilities": {},
                    },
                },
            }
        )
        assert response is not None
        lines = self.lines()
        self.assertEqual(lines[0]["event"], "initialize")
        self.assertEqual(lines[0]["client"], {"name": None, "version": None})


class StdioTests(unittest.TestCase):
    def exchange(self, messages: list[Any]) -> list[dict[str, Any]]:
        lines = "".join((m if isinstance(m, str) else json.dumps(m)) + "\n" for m in messages)
        done = subprocess.run(
            [sys.executable, "-m", "pharaohs", "mcp", "--root", str(ROOT)],
            input=lines,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=True,
            cwd=ROOT,
        )
        return [json.loads(line) for line in done.stdout.splitlines()]

    def test_a_modern_round_trip_over_stdio(self) -> None:
        out = self.exchange(
            [
                request("server/discover", ident=1),
                request("tools/call", {"name": "assess", "arguments": {"text": "rm -rf ~"}}, ident=2),
                "{not json",
            ]
        )
        self.assertEqual([m.get("id") for m in out], [1, 2, None])
        self.assertEqual(out[1]["result"]["structuredContent"]["risk_level"], "critical")
        self.assertEqual(out[2]["error"]["code"], -32700)

    def test_a_legacy_round_trip_over_stdio(self) -> None:
        out = self.exchange(
            [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2025-11-25", "capabilities": {}},
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "explain_declaration", "arguments": {"id": "D01"}},
                },
            ]
        )
        self.assertEqual([m["id"] for m in out], [1, 2])
        self.assertEqual(out[1]["result"]["structuredContent"]["id"], "D01")


if __name__ == "__main__":
    unittest.main()


class RobustnessTests(unittest.TestCase):
    """One bad message must never stop the server answering the next (Gate 3 code review)."""

    def exchange(self, *lines: bytes) -> list[dict[str, Any]]:
        import io

        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding="utf-8", errors="strict", newline="\n")
        mcp.serve(ROOT, io.BytesIO(b"\n".join(lines) + b"\n"), out)
        out.flush()
        return [json.loads(line) for line in raw.getvalue().decode("utf-8").splitlines()]

    def test_a_lone_surrogate_in_a_tool_name(self) -> None:
        call = b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"x\\ud800","arguments":{}}}'
        ping = b'{"jsonrpc":"2.0","id":2,"method":"ping"}'
        init = (
            b'{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-06-18",'
            b'"capabilities":{},"clientInfo":{"name":"t","version":"1"}}}'
        )
        replies = self.exchange(init, call, ping)[1:]
        self.assertEqual([reply["id"] for reply in replies], [1, 2])
        self.assertIn("error", replies[0])

    def test_deeply_nested_input(self) -> None:
        deep = b'{"jsonrpc":"2.0","id":1,"method":"ping","params":' + b'{"a":' * 100_000 + b"1" + b"}" * 100_001
        ping = b'{"jsonrpc":"2.0","id":2,"method":"ping"}'
        replies = self.exchange(deep, ping)
        self.assertEqual(replies[0]["error"]["code"], mcp.PARSE_ERROR)
        self.assertEqual(replies[1]["id"], 2)
