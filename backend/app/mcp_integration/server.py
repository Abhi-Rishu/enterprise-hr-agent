from mcp.server import MCPServer

from pydantic import BaseModel


mcp_server = MCPServer(
    "WorkforceIQ AI"
)


class MCPHealthResponse(BaseModel):

    service: str

    status: str

    transport: str


@mcp_server.tool()
def get_system_status() -> MCPHealthResponse:
    """
    Return the WorkforceIQ MCP service status.

    This tool does not access employee information
    or other confidential HR records.
    """

    return MCPHealthResponse(
        service="WorkforceIQ MCP",
        status="healthy",
        transport="stdio",
    )


def main():

    mcp_server.run(
        transport="stdio"
    )


if __name__ == "__main__":

    main()