import base64
import io
import json
import os
import sys
import threading
import zipfile
from http.client import HTTPConnection

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from common import ROOT, read_json
from web_app import local_server


@pytest.fixture
def browser_server():
    with local_server(0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(timeout=3)


def http_request(port, method, path, value=None, origin=None, extra=None):
    connection = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        headers = dict(extra or {})
        headers["Origin"] = origin if origin is not None else f"http://127.0.0.1:{port}"
        if value is not None:
            headers["Content-Type"] = "application/json"
        connection.request(method, path, None if value is None else json.dumps(value), headers=headers)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def test_browser_page_catalog_and_private_package(browser_server):
    status, headers, page = http_request(browser_server, "GET", "/")
    assert status == 200
    assert b"Prepare a consumer complaint" in page
    assert headers["Cache-Control"] == "no-store"
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    status, _, body = http_request(browser_server, "GET", "/api/catalog")
    assert status == 200 and "ke-payment-complaint" in json.loads(body)["examples"]
    status, _, body = http_request(browser_server, "GET", "/api/examples/ke-subscription-follow-up")
    assert status == 200
    request = {"case": json.loads(body)}
    status, headers, body = http_request(browser_server, "POST", "/api/package", request)
    assert status == 200 and headers["Content-Type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        result = json.loads(archive.read("assessment.json"))
        assert result["calculation"] is None
        assert result["escalation"] is None
        assert "follow-up.txt" in archive.namelist()


def test_browser_refuses_foreign_origin_and_untrusted_host(browser_server):
    request = {"case": read_json(ROOT / "examples/us-flight.json")}
    status, _, _ = http_request(browser_server, "POST", "/api/assessment", request, origin="https://invalid.test")
    assert status == 403
    status, _, _ = http_request(browser_server, "GET", "/", extra={"Host": "invalid.test"})
    assert status == 403


def test_browser_validation_withholds_unconfirmed_sources(browser_server):
    case = read_json(ROOT / "examples/us-flight.json")
    status, _, body = http_request(browser_server, "POST", "/api/assessment", {"case": case})
    assert status == 200
    result = json.loads(body)
    assert result["status"] == "uncertain"
    assert result["calculation"] is result["escalation"] is None
    case["free_text"] = "DO-NOT-ECHO"
    status, _, body = http_request(browser_server, "POST", "/api/assessment", {"case": case})
    assert status == 400 and b"DO-NOT-ECHO" not in body


def test_mcp_session_lists_tools_and_returns_a_draft_package():
    async def test_session():
        environment = {key: os.environ[key] for key in ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE") if key in os.environ}
        server = StdioServerParameters(
            command=sys.executable, args=[str(ROOT / "scripts" / "mcp_server.py")], env=environment,
        )
        with anyio.fail_after(25):
            async with stdio_client(server) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    assert {tool.name for tool in tools.tools} == {"assess_case", "build_case_package"}
                    assert all(tool.annotations.readOnlyHint for tool in tools.tools)
                    resources = await session.list_resources()
                    assert {str(resource.uri) for resource in resources.resources} == {
                        "claimkit://schemas/case", "claimkit://references/registry", "claimkit://examples/kenya",
                    }
                    case = read_json(ROOT / "examples/ke-subscription-follow-up.json")
                    reply = await session.call_tool("build_case_package", {"case": case})
                    assert not reply.isError
                    payload = reply.structuredContent
                    assert payload["assessment"]["escalation"] is None
                    with zipfile.ZipFile(io.BytesIO(base64.b64decode(payload["package_base64"]))) as archive:
                        assert "follow-up.txt" in archive.namelist()
                    case["private_note"] = "DO-NOT-ECHO"
                    rejected = await session.call_tool("assess_case", {"case": case})
                    assert rejected.isError and "DO-NOT-ECHO" not in str(rejected.content)

    anyio.run(test_session)
