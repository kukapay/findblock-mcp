"""
FindBlock MCP Server

A Model Context Protocol (MCP) server that integrates with the FindBlock API.
This server exposes tools for querying EVM blockchain metadata, finding blocks by timestamp,
and proxying RPC requests to over 1,000 EVM chains.

Updated to use httpx for HTTP requests and format tool outputs with Markdown for readability.
Retained Pydantic models for structured parsing, with Markdown conversion done separately in each tool.

To run:
1. Create a new uv project: uv init findblock-mcp && cd findblock-mcp
2. Add dependencies: uv add "mcp[cli]" httpx pydantic
3. Save this as findblock_mcp.py
4. Run in development: uv run mcp dev findblock_mcp.py
5. Or install to Claude Desktop: uv run mcp install findblock_mcp.py

Full documentation: https://modelcontextprotocol.io
FindBlock API: https://findblock.xyz
"""

from typing import List, Optional, Any
from pydantic import BaseModel, Field

import httpx

from mcp.server.fastmcp import FastMCP


# Pydantic models for structured output (based on FindBlock OpenAPI schema)
class Chain(BaseModel):
    """Chain information from FindBlock API."""
    name: str = Field(..., description="Name of the blockchain")
    chain_id: int = Field(..., description="EVM Chain ID")


class Block(BaseModel):
    """Block information from FindBlock API."""
    number: int = Field(..., description="Block number")
    timestamp: int = Field(..., description="Block timestamp (UNIX)")
    hash: str = Field(..., description="Block hash")
    parent_hash: Optional[str] = Field(None, description="Parent block hash")


class JsonRpcResponse(BaseModel):
    """JSON-RPC response structure from proxying."""
    jsonrpc: str
    id: int
    result: Optional[Any] = None
    error: Optional[dict] = None


# Base URL for FindBlock API
BASE_URL = "https://api.findblock.xyz/v1"


# Create the MCP server
mcp = FastMCP("FindBlock MCP Server")


@mcp.tool()
async def list_chains() -> str:
    """
    Get a list of all available EVM chains supported by FindBlock.
    
    Returns a Markdown-formatted list of chains with their names and IDs.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/chain")
        response.raise_for_status()
        data: List[dict] = response.json()
        chains = [Chain(name=chain["name"], chain_id=chain["chainId"]) for chain in data]
    
    # Markdown conversion specific to list_chains
    md = "### Available Chains\n\n"
    for chain in chains:
        md += f"- **{chain.name}** (Chain ID: {chain.chain_id})\n"
    return md


@mcp.tool()
async def get_chain(chain_id: int) -> str:
    """
    Get detailed information for a specific EVM chain by its Chain ID.
    
    Args:
        chain_id: The EVM Chain ID (e.g., 1 for Ethereum Mainnet)
    
    Returns Markdown-formatted chain details.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/chain/{chain_id}")
        response.raise_for_status()
        data: dict = response.json()
        chain = Chain(name=data["name"], chain_id=data["chainId"])
    
    # Markdown conversion specific to get_chain
    return f"### Chain Details\n\n- **Name:** {chain.name}\n- **Chain ID:** {chain.chain_id}"


@mcp.tool()
async def find_block_before(
    chain_id: int,
    timestamp: int,
    inclusive: bool = False
) -> str:
    """
    Find the block immediately before (or at, if inclusive) a given UNIX timestamp.
    
    Args:
        chain_id: The EVM Chain ID
        timestamp: UNIX timestamp (seconds since epoch)
        inclusive: If True, include the block at the exact timestamp if it exists
    
    Returns Markdown-formatted block details.
    """
    params = {"inclusive": inclusive}
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/chain/{chain_id}/block/before/{timestamp}",
            params=params
        )
        response.raise_for_status()
        data: dict = response.json()
        block = Block(
            number=data["number"],
            timestamp=data["timestamp"],
            hash=data["hash"],
            parent_hash=data.get("parentHash")
        )
    
    # Markdown conversion specific to find_block_before
    return f"""### Block Details (Before Timestamp)
- **Number:** {block.number}
- **Timestamp:** {block.timestamp} (UNIX)
- **Hash:** `{block.hash}`
- **Parent Hash:** `{block.parent_hash or 'None'}`"""


@mcp.tool()
async def find_block_after(
    chain_id: int,
    timestamp: int,
    inclusive: bool = False
) -> str:
    """
    Find the block immediately after (or at, if inclusive) a given UNIX timestamp.
    
    Args:
        chain_id: The EVM Chain ID
        timestamp: UNIX timestamp (seconds since epoch)
        inclusive: If True, include the block at the exact timestamp if it exists
    
    Returns Markdown-formatted block details.
    """
    params = {"inclusive": inclusive}
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/chain/{chain_id}/block/after/{timestamp}",
            params=params
        )
        response.raise_for_status()
        data: dict = response.json()
        block = Block(
            number=data["number"],
            timestamp=data["timestamp"],
            hash=data["hash"],
            parent_hash=data.get("parentHash")
        )
    
    # Markdown conversion specific to find_block_after
    return f"""### Block Details (After Timestamp)
- **Number:** {block.number}
- **Timestamp:** {block.timestamp} (UNIX)
- **Hash:** `{block.hash}`
- **Parent Hash:** `{block.parent_hash or 'None'}`"""


@mcp.tool()
async def rpc_call(
    chain_id: int,
    method: str,
    params: List[Any] = [],
    request_id: int = 1
) -> str:
    """
    Proxy an EVM JSON-RPC request to the best-performing RPC endpoint for the chain.
    
    Args:
        chain_id: The EVM Chain ID
        method: RPC method (e.g., 'eth_blockNumber', 'eth_getBlockByNumber')
        params: List of parameters for the method
        request_id: Unique ID for the request
    
    Returns Markdown-formatted JSON-RPC response (success or error).
    """
    rpc_request = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
        "id": request_id
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/chain/{chain_id}/rpc/use",
            json=rpc_request
        )
        response.raise_for_status()
        data: dict = response.json()
        rpc_response = JsonRpcResponse(
            jsonrpc=data["jsonrpc"],
            id=data["id"],
            result=data.get("result"),
            error=data.get("error")
        )
    
    # Markdown conversion specific to rpc_call
    if rpc_response.error:
        return f"### RPC Error\n\n**Code:** {rpc_response.error.get('code', 'Unknown')}\n**Message:** {rpc_response.error.get('message', 'No message')}"
    else:
        return f"### RPC Result\n\n**ID:** {rpc_response.id}\n**Result:** ```json\n{rpc_response.result}\n```"


if __name__ == "__main__":
    mcp.run(transport=transport)
