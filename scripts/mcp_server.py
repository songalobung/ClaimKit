"""Run ClaimKit as a local MCP server over stdio."""
from base64 import b64encode
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations

from common import CaseError, ROOT
from service import run_case

mcp = FastMCP("ClaimKit")
LOCAL_TOOL = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


@mcp.resource("claimkit://schemas/case", mime_type="application/json")
def case_schema() -> str:
    """Closed input schema. Use generated IDs and omit free-text evidence."""
    return (ROOT / "schemas/case.schema.json").read_text(encoding="utf-8")


@mcp.resource("claimkit://references/registry", mime_type="application/json")
def source_registry() -> str:
    """Dated official links and the facts required by each reviewed rule."""
    return (ROOT / "references/registry.json").read_text(encoding="utf-8")


@mcp.resource("claimkit://examples/kenya", mime_type="application/json")
def sample_case() -> str:
    """Synthetic example for Kenya payment-service complaints."""
    return (ROOT / "examples/ke-payment-complaint.json").read_text(encoding="utf-8")


@mcp.tool(annotations=LOCAL_TOOL)
def assess_case(
    case: dict[str, Any], rule_source_checked: bool = False, route_source_checked: bool = False,
) -> dict[str, Any]:
    """Assess a structured case locally. Mark checks true only after verifying the applicable official sources."""
    try:
        return run_case(case, rule_source_checked, route_source_checked)
    except CaseError as exc:
        raise ToolError(str(exc)) from None


@mcp.tool(annotations=LOCAL_TOOL)
def build_case_package(
    case: dict[str, Any], rule_source_checked: bool = False, route_source_checked: bool = False,
) -> dict[str, Any]:
    """Return a local draft ZIP as base64 and its assessment. This never sends a complaint or writes a file."""
    try:
        payload, assessment = run_case(case, rule_source_checked, route_source_checked, package=True)
    except CaseError as exc:
        raise ToolError(str(exc)) from None
    return {
        "assessment": assessment,
        "filename": f"{assessment['case_id']}.zip",
        "media_type": "application/zip",
        "package_base64": b64encode(payload).decode("ascii"),
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
