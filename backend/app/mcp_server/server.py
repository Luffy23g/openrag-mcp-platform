"""OpenRAG MCP server (stdio transport).

This is a thin client of the REST API. It logs in as one OpenRAG user, so the
same ownership rules apply: it can only see that user's documents.

Settings come from environment variables, never from the code:
  OPENRAG_API_URL         default http://127.0.0.1:8000
  OPENRAG_MCP_USERNAME    the OpenRAG account to act as
  OPENRAG_MCP_PASSWORD    its password

Never print() here: on stdio, stdout is the protocol. Use logging (stderr).
"""

import logging
import os

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

logger = logging.getLogger("openrag.mcp")

API_URL = os.environ.get("OPENRAG_API_URL", "http://127.0.0.1:8000").rstrip("/")
USERNAME = os.environ.get("OPENRAG_MCP_USERNAME", "")
PASSWORD = os.environ.get("OPENRAG_MCP_PASSWORD", "")

mcp = MCPServer("OpenRAG")
_token: str | None = None


async def _login(client: httpx.AsyncClient) -> None:
    global _token
    if not USERNAME or not PASSWORD:
        raise ToolError(
            "Set OPENRAG_MCP_USERNAME and OPENRAG_MCP_PASSWORD for the MCP server."
        )
    resp = await client.post(
        f"{API_URL}/api/v1/auth/login",
        data={"username": USERNAME, "password": PASSWORD},
    )
    if resp.status_code != 200:
        raise ToolError("OpenRAG login failed: check the MCP username and password.")
    _token = resp.json()["access_token"]
    logger.info("logged in to OpenRAG as %s", USERNAME)


async def _call(method: str, path: str, json: dict | None = None):
    """Call the REST API with the bearer token; log in again once if it expired."""
    global _token
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = None
            for attempt in (1, 2):
                if _token is None:
                    await _login(client)
                resp = await client.request(
                    method,
                    f"{API_URL}/api/v1{path}",
                    json=json,
                    headers={"Authorization": f"Bearer {_token}"},
                )
                if resp.status_code == 401 and attempt == 1:
                    _token = None  # expired token: log in again and retry once
                    continue
                break
    except httpx.ConnectError:
        raise ToolError(f"Cannot reach the OpenRAG API at {API_URL}. Is uvicorn running?")
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except ValueError:
            detail = resp.text
        raise ToolError(f"OpenRAG API error {resp.status_code}: {detail}")
    return resp.json()


@mcp.tool()
async def list_documents() -> str:
    """List the documents this OpenRAG user has uploaded."""
    docs = await _call("GET", "/documents")
    if not docs:
        return "No documents uploaded yet."
    return "\n".join(
        f"- {d['filename']} (id {d['doc_id']}, {d['chunks']} chunks)" for d in docs
    )


@mcp.tool()
async def search_documents(question: str, k: int = 4) -> str:
    """Find the passages in the uploaded documents closest to a question.

    Returns the raw passages with file names. A smaller distance means a closer match.
    """
    k = max(1, min(k, 10))
    data = await _call("POST", "/documents/ask", {"question": question, "k": k})
    results = data["results"]
    if not results:
        return "No matching passages."
    return "\n\n".join(
        f"[{i}] {r['filename']} (chunk {r['chunk_index']}, distance {r['distance']:.3f})\n{r['text']}"
        for i, r in enumerate(results, start=1)
    )


@mcp.tool()
async def answer_question(question: str) -> str:
    """Answer a question using ONLY the uploaded documents, with numbered sources.

    If the documents do not contain the answer, it says so instead of guessing.
    """
    data = await _call("POST", "/documents/answer", {"question": question})
    text = data["answer"]
    if data["sources"]:
        text += "\n\nSources:\n" + "\n".join(
            f"[{s['n']}] {s['filename']} (chunk {s['chunk_index']})" for s in data["sources"]
        )
    return text


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)  # stderr by default
    mcp.run()