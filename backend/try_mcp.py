"""Try the OpenRAG MCP server the way an AI tool would: start it, list tools, call two."""
import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server.server"],
        env={**os.environ},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("tools:", [t.name for t in (await session.list_tools()).tools])
            calls = [
                ("list_documents", {}),
                ("answer_question", {"question": "How do I reset a locked account?"}),
            ]
            for name, args in calls:
                result = await session.call_tool(name, args)
                print(f"\n{name} -> {'ERROR' if result.is_error else 'ok'}")
                print(result.content[0].text)


asyncio.run(main())