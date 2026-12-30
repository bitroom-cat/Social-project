"""FastMCP server entrypoint for the Social Automation Hub."""

import argparse
from typing import Literal

from mcp.server.fastmcp import FastMCP

from social_hub.mcp_server.tools import register_tools

SERVER_NAME = "Social Automation Hub"
SERVER_INSTRUCTIONS = (
    "Multi-platform social media campaign & publishing hub. "
    "Use list_platforms and get_brand_guidelines before drafting variants, "
    "validate_draft_variant to pre-flight copy, create_publishing_plan to stage "
    "posts, and approve_and_publish_plan only after human approval."
)


def create_server(host: str = "127.0.0.1", port: int = 8001) -> FastMCP:
    """Build and configure the FastMCP server with all registered tools."""
    server = FastMCP(
        name=SERVER_NAME,
        instructions=SERVER_INSTRUCTIONS,
        host=host,
        port=port,
    )
    register_tools(server)
    return server


mcp = create_server()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m social_hub.mcp_server",
        description="Run the Social Automation Hub MCP server.",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="stdio",
        help="MCP transport mode (default: stdio).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host when using --transport streamable-http (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8001,
        help="Bind port when using --transport streamable-http (default: 8001).",
    )
    args = parser.parse_args(argv)

    transport: Literal["stdio", "streamable-http"] = args.transport
    server = (
        mcp
        if transport == "stdio"
        else create_server(host=args.host, port=args.port)
    )
    server.run(transport=transport)


if __name__ == "__main__":
    main()
