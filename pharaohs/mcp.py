"""A read-only MCP server over stdio, in the standard library only.

Dual-era, per the Model Context Protocol revision 2026-07-28: a request carrying ``_meta`` is served statelessly
under 2026-07-28; an ``initialize`` request selects 2025-11-25 semantics for the rest of the process. Four tools,
none of which writes anything: ``assess``, ``route``, ``explain_declaration`` and ``verify_ledger``.

stdout carries only protocol messages, one JSON object per line; diagnostics go to stderr; the server exits on EOF.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import IO, Any

from . import __version__, ledger
from ._identity import NAME
from .policy import assess
from .policy.citations import INDEX_PATH
from .scan import redact_text
from .schema import validate_payload

MODERN = ("2026-07-28",)
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26")  # same tools surface; older clients ignore new fields
SUPPORTED = [*MODERN, *LEGACY]
META_VERSION = "io.modelcontextprotocol/protocolVersion"
META_CAPABILITIES = "io.modelcontextprotocol/clientCapabilities"
TTL_MS = 3_600_000  # the tool list changes only with a new release
INSTRUCTIONS = (
    "Pharaohs rates the risk of a coding task and checks evidence. Call assess before acting on a task; follow its "
    "workflow and controls. Call route to find the skill for a stage, explain_declaration for what a declaration "
    "requires, and verify_ledger to check an evidence ledger. Every tool is read-only."
)
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603
UNSUPPORTED_VERSION = -32022


def _schema(properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


TOOLS: list[dict[str, Any]] = [
    {
        "name": "assess",
        "title": "Assess a task's risk",
        "description": (
            "Rate a coding task: risk level, workflow mode, required controls, and the declarations at stake."
        ),
        "inputSchema": _schema({"text": {"type": "string", "minLength": 1, "maxLength": 20000}}, ["text"]),
    },
    {
        "name": "route",
        "title": "Route a task to skills",
        "description": "Select the smallest set of confident skill matches for a task from the Pharaohs catalog.",
        "inputSchema": _schema(
            {
                "task": {"type": "string", "minLength": 1, "maxLength": 2000},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20},
            },
            ["task"],
        ),
    },
    {
        "name": "explain_declaration",
        "title": "Explain a declaration",
        "description": (
            "What a Pharaohs declaration (D01 to D42) requires, why, how severe a breach is, and which rules detect it."
        ),
        "inputSchema": _schema({"id": {"type": "string", "pattern": "^D[0-9]{2}$"}}, ["id"]),
    },
    {
        "name": "verify_ledger",
        "title": "Verify an evidence ledger",
        "description": (
            "Check a Pharaohs ledger file (inside the server's root) against the ledger spec, "
            "optionally against an anchor SEQ:HASH."
        ),
        "inputSchema": _schema(
            {
                "path": {"type": "string", "minLength": 1, "maxLength": 1000},
                "anchor": {"type": "string", "maxLength": 200},
            },
            ["path"],
        ),
    },
]
for _tool in TOOLS:
    _tool["annotations"] = dict(READ_ONLY)


class ToolError(Exception):
    """A tool could not do what was asked; reported in the result with ``isError: true``."""


@lru_cache(maxsize=1)
def _declarations() -> dict[str, dict[str, Any]]:
    payload = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    return {entry["id"]: entry for entry in payload["declarations"]}


class Server:
    def __init__(
        self,
        root: Path,
        skills: Path | None = None,
        *,
        audit_path: Path | None = None,
    ) -> None:
        self.root = root
        self.skills = skills  # a skills directory to route over when ``root`` is not a Pharaohs checkout
        self.legacy: str | None = None  # the negotiated 2025-11-25-era version, once initialize has been seen
        self._records: list[Any] | None = None
        self._audit_path = audit_path
        self._client: dict[str, str | None] = {"name": None, "version": None}
        self.tools: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
            "assess": self._assess,
            "route": self._route,
            "explain_declaration": self._explain,
            "verify_ledger": self._verify,
        }

    # audit -----------------------------------------------------------------------------------------------------

    def _audit(self, event: dict[str, Any]) -> None:
        """Append one JSON line to the audit log, or do nothing when it is disabled.

        The log is local and opt-in (``PHARAOHS_MCP_AUDIT`` names the file). It can contain task text the
        user typed, so it must be protected like a transcript; the arguments are hashed and redacted.
        """
        if self._audit_path is None:
            return
        event = {"ts": datetime.now(UTC).isoformat(), **event}
        self._audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self._audit_path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n")

    def _record_client(self, params: dict[str, Any]) -> None:
        client = params.get("clientInfo")
        if not isinstance(client, dict):
            meta = params.get("_meta")
            client = meta.get("io.modelcontextprotocol/clientInfo") if isinstance(meta, dict) else None
        if isinstance(client, dict):
            self._client = {
                "name": client["name"] if isinstance(client.get("name"), str) else None,
                "version": client["version"] if isinstance(client.get("version"), str) else None,
            }
        self._audit({"event": "initialize", "client": dict(self._client)})

    def _record_call(
        self,
        name: str,
        arguments: dict[str, Any],
        *,
        level: str | None,
        failed: bool,
        started: float,
    ) -> None:
        redacted, _findings = redact_text(
            json.dumps(arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        )
        self._audit(
            {
                "event": "tools/call",
                "client": dict(self._client),
                "tool": name,
                "arguments_sha256": hashlib.sha256(
                    json.dumps(arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                ).hexdigest(),
                "arguments_redacted": redacted,
                "level": level,
                "is_error": failed,
                "duration_ms": int((time.monotonic() - started) * 1000),
            }
        )

    # tools -----------------------------------------------------------------------------------------------------

    def _assess(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return assess(arguments["text"]).to_dict()

    def _route(self, arguments: dict[str, Any]) -> dict[str, Any]:
        from .cli import load_records, route_payload  # the CLI module is large; load it only when routing

        if not self._records:  # an empty result is not cached: skills may be installed while the server runs
            checkout = (self.root / "hieroglyphics" / "canon" / "canon.json").is_file()
            self._records = load_records(self.root)[0] if checkout else self._installed_skills()
            if not self._records:
                raise ToolError(
                    f"no skills in {self.root}: start the server with --root at a Pharaohs checkout, "
                    "or install the canon skills into the project"
                )
        return route_payload(self._records, arguments["task"], arguments.get("limit", 5))

    def _installed_skills(self) -> list[Any]:
        """Skills an install put in this project (any harness's skills directory), or in ``self.skills``."""
        from .adapters import load_harnesses
        from .skilllib.frontmatter import read_skill_file
        from .skilllib.registry import record_from_metadata

        found = {".agents/skills"} | {
            str(h.capabilities["skills_dir"]) for h in load_harnesses().values() if h.capabilities["skills_dir"]
        }
        directories = ([self.skills] if self.skills else []) + [self.root / name for name in sorted(found)]
        records: dict[str, Any] = {}
        for directory in directories:
            for path in sorted(directory.rglob("SKILL.md")) if directory.is_dir() else []:
                try:
                    record = record_from_metadata(read_skill_file(path)[0], path, root=self.root)
                except (OSError, ValueError, AttributeError):
                    continue  # not a Pharaohs skill; another tool's file
                records.setdefault(record.id, record)
        return list(records.values())

    def _explain(self, arguments: dict[str, Any]) -> dict[str, Any]:
        entry = _declarations().get(arguments["id"])
        if entry is None:
            raise ToolError(f"no declaration {arguments['id']}; they run from D01 to D{len(_declarations()):02d}")
        return {
            "id": entry["id"],
            "category": entry["category"],
            "statement": entry["statement"],
            "severity": entry["severity"],
            "enforcement": entry["enforcement"],
            "rationale": entry["rationale"],
            "rules": sorted({detect["rule"] for detect in entry["detects"]}),
        }

    def _verify(self, arguments: dict[str, Any]) -> dict[str, Any]:
        root = self.root.resolve()
        path = (root / arguments["path"]).resolve()
        if path != root and root not in path.parents:
            raise ToolError("the ledger path must be inside the server's root")
        if not path.is_file():
            raise ToolError(f"no ledger file at {arguments['path']}")
        anchor = None
        if arguments.get("anchor"):
            try:
                anchor = ledger.parse_anchor(arguments["anchor"])
            except ledger.LedgerError as error:
                raise ToolError(str(error)) from None
        try:
            result = ledger.verify(path, anchor)
        except UnicodeDecodeError:
            raise ToolError("the ledger is not UTF-8 text") from None
        problem = result.error
        return {
            "valid": problem is None,
            "entries": len(result.entries),
            "error": None
            if problem is None
            else {"code": problem.code, "line": problem.line, "message": problem.message},
        }

    # protocol --------------------------------------------------------------------------------------------------

    def _call(self, params: dict[str, Any], modern: bool) -> dict[str, Any]:
        name = params.get("name")
        if not isinstance(name, str) or name not in self.tools:
            raise _Protocol(INVALID_PARAMS, f"Unknown tool: {name}")
        arguments = params.get("arguments", {})
        if not isinstance(arguments, dict):
            raise _Protocol(INVALID_PARAMS, "arguments must be an object")
        schema = next(tool["inputSchema"] for tool in TOOLS if tool["name"] == name)
        problems = validate_payload(arguments, schema, path="arguments")
        started = time.monotonic()
        try:
            if problems:
                raise ToolError("; ".join(problems))
            content: dict[str, Any] | None = self.tools[name](arguments)
            text, failed = json.dumps(content, ensure_ascii=False), False
        except ToolError as error:
            content, text, failed = None, str(error), True
        except Exception as error:  # a bug must not kill the server or reach stdout as a traceback
            print(f"{NAME} mcp: {name} failed: {error!r}", file=sys.stderr)
            content, text, failed = None, f"{name} failed: {type(error).__name__}", True
        try:
            level = content.get("risk_level") if isinstance(content, dict) else None
            self._record_call(name, arguments, level=level, failed=failed, started=started)
        except OSError as error:
            print(f"{NAME} mcp: audit log: {error}", file=sys.stderr)
        result: dict[str, Any] = {"content": [{"type": "text", "text": text}], "isError": failed}
        if content is not None:
            result["structuredContent"] = content
        if modern:
            result = {"resultType": "complete", **result}
        return result

    def _list(self, modern: bool) -> dict[str, Any]:
        if not modern:
            return {"tools": TOOLS}
        return {"resultType": "complete", "tools": TOOLS, "ttlMs": TTL_MS, "cacheScope": "public"}

    def _discover(self) -> dict[str, Any]:
        return {
            "resultType": "complete",
            "supportedVersions": SUPPORTED,
            "capabilities": {"tools": {}},
            "_meta": {"io.modelcontextprotocol/serverInfo": {"name": NAME, "version": __version__}},
            "instructions": INSTRUCTIONS,
            "ttlMs": TTL_MS,
            "cacheScope": "public",
        }

    def _initialize(self, params: dict[str, Any]) -> dict[str, Any]:
        requested = params.get("protocolVersion")
        self.legacy = requested if requested in LEGACY else LEGACY[0]
        try:
            self._record_client(params)
        except OSError as error:
            print(f"{NAME} mcp: audit log: {error}", file=sys.stderr)
        return {
            "protocolVersion": self.legacy,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": NAME, "version": __version__},
            "instructions": INSTRUCTIONS,
        }

    def handle(self, message: Any) -> dict[str, Any] | None:
        """One JSON-RPC message in; the response out, or ``None`` for a notification."""
        if (
            not isinstance(message, dict)
            or message.get("jsonrpc") != "2.0"
            or not isinstance(message.get("method"), str)
        ):
            ident = message.get("id") if isinstance(message, dict) else None
            return _error(ident if isinstance(ident, (str, int)) else None, INVALID_REQUEST, "Invalid request")
        if "id" not in message:
            if message["method"] == "notifications/initialized" and self.legacy is None:
                print(f"{NAME} mcp: notifications/initialized before initialize", file=sys.stderr)
            return None  # notifications get no response (cancellation is moot: every call is synchronous)
        ident = message["id"]
        if isinstance(ident, bool) or not isinstance(ident, (str, int)):
            return _error(None, INVALID_REQUEST, "The id must be a string or an integer")
        params = message.get("params", {})
        if not isinstance(params, dict):
            return _error(ident, INVALID_PARAMS, "params must be an object")
        try:
            return {"jsonrpc": "2.0", "id": ident, "result": self._dispatch(message["method"], params)}
        except _Protocol as error:
            return _error(ident, error.code, error.message, error.data)

    def _dispatch(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        if method == "initialize":
            return self._initialize(params)
        meta = params.get("_meta")
        if isinstance(meta, dict) and META_VERSION in meta:
            version = meta[META_VERSION]
            if version not in MODERN:
                raise _Protocol(
                    UNSUPPORTED_VERSION,
                    "Unsupported protocol version",
                    {"supported": SUPPORTED, "requested": version},
                )
            if not isinstance(meta.get(META_CAPABILITIES), dict):
                raise _Protocol(INVALID_PARAMS, f"_meta must carry {META_CAPABILITIES}")
            modern = True
        elif self.legacy is not None:
            modern = False
        else:
            raise _Protocol(INVALID_PARAMS, f"_meta must carry {META_VERSION} and {META_CAPABILITIES}")
        if method == "server/discover" and modern:
            return self._discover()
        if method == "tools/list":
            return self._list(modern)
        if method == "tools/call":
            return self._call(params, modern)
        if method == "ping" and not modern:
            return {}
        raise _Protocol(METHOD_NOT_FOUND, f"Method not found: {method}")


class _Protocol(Exception):
    def __init__(self, code: int, message: str, data: Any = None) -> None:
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


def _error(ident: str | int | None, code: int, message: str, data: Any = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": ident, "error": error}


def serve(
    root: Path,
    stdin: IO[bytes] | None = None,
    stdout: IO[str] | None = None,
    *,
    skills: Path | None = None,
    audit_path: Path | None = None,
) -> int:
    """Read newline-delimited JSON-RPC from stdin until EOF; write one response line per request."""
    reader = stdin if stdin is not None else sys.stdin.buffer
    if stdout is None and isinstance(sys.stdout, io.TextIOWrapper):
        # MCP stdio is UTF-8 with \n framing; Windows would otherwise write the ANSI code page and \r\n.
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    writer = stdout if stdout is not None else sys.stdout
    if audit_path is None:
        named = os.environ.get("PHARAOHS_MCP_AUDIT")
        audit_path = Path(named) if named else None
    server = Server(root, skills, audit_path=audit_path)
    for raw in reader:
        line = raw.strip()
        if not line:
            continue
        try:
            message = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError):
            response: dict[str, Any] | None = _error(None, PARSE_ERROR, "Parse error")
        else:
            try:
                response = server.handle(message)
            except Exception:  # one bad message must not stop the server answering the next
                ident = message.get("id") if isinstance(message, dict) else None
                ident = ident if isinstance(ident, (str, int)) and not isinstance(ident, bool) else None
                response = _error(ident, INTERNAL_ERROR, "Internal error")
        if response is not None:
            # ASCII escapes keep a lone surrogate echoed from the request from failing the UTF-8 write.
            writer.write(json.dumps(response, ensure_ascii=True, separators=(",", ":")) + "\n")
            writer.flush()
    return 0
