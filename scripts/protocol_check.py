"""Real MCP SDK stdio/schema check; no CATIA calls."""
import asyncio
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from jsonschema import Draft202012Validator

async def main():
    params=StdioServerParameters(command=sys.executable,args=['-m','catia_mcp'],cwd=str(Path(__file__).resolve().parents[1]))
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            tools=(await session.list_tools()).tools
            assert len({t.name for t in tools})==len(tools)
            for t in tools:Draft202012Validator.check_schema(t.inputSchema)
            error=await session.call_tool('catia_nonexistent_probe',{})
            assert error.isError, 'Unknown tool must be an MCP error'
            print(f'PASS: MCP handshake, {len(tools)} schemas, error propagation; no CATIA launched.')
if __name__=='__main__':asyncio.run(main())
