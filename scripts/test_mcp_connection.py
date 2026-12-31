import asyncio
import json
import sys

from mcp import (
    Client,
    StdioServerParameters,
)


async def main():

    print("=" * 60)
    print("WorkforceIQ AI - MCP Connectivity Test")
    print("=" * 60)

    server = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "backend.app.mcp_integration.server",
        ],
    )

    async with asyncio.timeout(30):

        async with Client(server) as client:

            print("\nMCP connection established.")

            # TEST 1: Discover available tools

            print("\nTEST 1: Tool Discovery")

            tools_result = await client.list_tools()

            tool_names = [
                tool.name
                for tool in tools_result.tools
            ]

            print("\nAvailable Tools:")

            for tool in tools_result.tools:

                print(f"  - {tool.name}")

                print(
                    f"    Description: {tool.description}"
                )

                print(
                    "    Input Schema:",
                    json.dumps(
                        tool.input_schema,
                        indent=2,
                    ),
                )

            assert (
                "get_system_status"
                in tool_names
            )

            print("\nTool discovery passed.")

            # TEST 2: Execute an MCP tool

            print("\nTEST 2: MCP Tool Execution")

            result = await client.call_tool(
                "get_system_status",
                arguments={},
            )

            assert not result.is_error

            data = result.structured_content

            assert isinstance(data, dict)

            print("\nStructured Response:")

            print(
                json.dumps(
                    data,
                    indent=4,
                )
            )

            assert (
                data["service"]
                == "WorkforceIQ MCP"
            )

            assert data["status"] == "healthy"

            assert data["transport"] == "stdio"

            print("\nTool execution passed.")

    print("\nMCP connection closed successfully.")

    print("\n" + "=" * 60)
    print("All MCP connectivity checks passed.")
    print("=" * 60)


if __name__ == "__main__":

    asyncio.run(main())