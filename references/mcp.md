# Local MCP server

Install the optional requirements and run the server over standard input/output.

```sh
python -m pip install -r requirements-mcp.txt
python scripts/mcp_server.py
```

Add the Python executable and the absolute path to `scripts/mcp_server.py` as the command and argument in your MCP client. For Codex, use a project-local MCP configuration or specify an executable from an environment with the dependencies installed.

```toml
[mcp_servers.claimkit]
command = "python"
args = ["/absolute/path/to/claimkit/scripts/mcp_server.py"]
```

The server exposes `assess_case` and `build_case_package`, and MCP resources for the case schema, public source registry, and a synthetic case. Tools accept a structured case object. They withhold calculations and routes unless the caller confirms the corresponding official sources were checked, and the source dates remain current. The package tool returns a ZIP as base64 with a suggested filename.

The transport is local stdio. The server does not run a public endpoint, write case files, or submit complaints. The MCP client can see supplied case facts and tool outputs, so send only structured details you intend that client to process.
