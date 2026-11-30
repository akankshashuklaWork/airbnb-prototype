"""R-1.3 / brief 7.2: agents never call one another over HTTP; every message between agents travels through Kafka.

The check reads the source of the agent and client code (it does not run anything) and lists every HTTP call made through a
client object (`.get/.post/.put/.patch/.delete/.request/.stream`). Each call must use a literal path that is on the
allow-list of data and model endpoints an agent may use as a tool call (docs/architecture.md section 3):

  * property-service: pool search, listing lookup, availability query
  * Ollama: text generation and embeddings

Anything else fails the test. That includes a path that is not a literal (it cannot be checked), a full URL, and any path
that names an agent or the ai-service. Adding a new tool call means adding its path here on purpose, in a pull request.

Limit: a call is recognised by the name of the object it is made on (client, http, session, requests, urllib). So the test
also pins which files may import an HTTP library at all; a new file that does must be reviewed and added here.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
# Agent processes and the clients they use. The *_check.py scripts under app/harness are command-line test tools that call
# the ai-service API as a guest would; they are not agents and are not scanned.
SCANNED = [*sorted((APP / "agents").glob("*.py")), *sorted((APP / "clients").glob("*.py"))]

ALLOWED_PATHS = {
    "/properties/search": "property-service: candidate pool (parser)",
    "/properties/get": "property-service: listing lookup (why-not)",
    "/properties/availability": "property-service: availability re-check (chair)",
    "/api/generate": "Ollama: parse and explain",
    "/api/embed": "Ollama: semantic cache embeddings",
}
CLIENT_METHODS = {"get", "post", "put", "patch", "delete", "request", "stream", "head"}
HTTP_NAMES = ("client", "http", "session", "requests", "urllib")
# Files that import an HTTP library today. All of them talk to property-service or Ollama only (checked below).
HTTP_IMPORTERS = {
    "agents/explainer.py", "agents/parser.py", "agents/requirements.py", "agents/semantic_cache.py",
    "clients/availability.py", "clients/properties.py",
}


def _receiver(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_receiver(node.value)}.{node.attr}"
    return type(node).__name__


def http_calls(source: str) -> list[tuple[int, str, str | None]]:
    """(line, receiver, literal path or None) for each call that looks like an HTTP client call."""
    calls = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in CLIENT_METHODS):
            continue
        receiver = _receiver(node.func.value)
        if not any(name in receiver.lower() for name in HTTP_NAMES):  # dictionaries also have .get(key)
            continue
        first = node.args[0] if node.args else None
        literal = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else None
        calls.append((node.lineno, receiver, literal))
    return calls


def imports_http_library(source: str) -> bool:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            continue
        if any(name.split(".")[0] in {"httpx", "requests", "urllib", "aiohttp", "http"} for name in names):
            return True
    return False


def violations(source: str) -> list[str]:
    found = []
    for line, receiver, path in http_calls(source):
        if path is None:
            found.append(f"line {line}: {receiver} makes an HTTP call whose path is not a literal, so it cannot be checked")
        elif path not in ALLOWED_PATHS:
            found.append(f"line {line}: {receiver} calls {path!r}, which is not an allowed tool-call path")
    return found


def test_the_scan_covers_the_agent_and_client_code():
    names = {path.name for path in SCANNED}
    assert {"parser.py", "chair.py", "explainer.py", "availability.py", "properties.py"} <= names


@pytest.mark.parametrize("path", SCANNED, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_agent_code_makes_no_http_call_outside_the_allowed_tool_paths(path):
    assert violations(path.read_text()) == []


def test_only_the_known_files_import_an_http_library():
    importers = {str(f.relative_to(APP)) for f in SCANNED if imports_http_library(f.read_text())}
    assert importers == HTTP_IMPORTERS


def test_every_allowed_path_is_actually_used_so_the_list_cannot_drift():
    used = {path for file in SCANNED for _, _, path in http_calls(file.read_text()) if path}
    assert used == set(ALLOWED_PATHS)


def test_the_scanner_catches_a_call_to_another_agent():
    bad = 'def go(self):\n    return self.client.post("/agent-matcher/rank", json={})\n'
    assert violations(bad) == ["line 2: self.client calls '/agent-matcher/rank', which is not an allowed tool-call path"]


def test_the_scanner_catches_a_call_to_the_ai_service_and_a_full_url():
    assert violations('client.get("/ai/tasks/x")\n') != []
    assert violations('http_client.post("http://127.0.0.1:8007/ai/requests")\n') != []


def test_the_scanner_flags_a_path_it_cannot_read():
    assert violations("def go(client, where):\n    client.post(where)\n") == [
        "line 2: client makes an HTTP call whose path is not a literal, so it cannot be checked"
    ]


def test_the_scanner_ignores_dictionary_lookups_and_allows_the_tool_paths():
    ok = 'payload.get("vote")\nrow.get("x", 1)\nself.client.post("/properties/search", json={})\nclient.post("/api/embed")\n'
    assert violations(ok) == []
