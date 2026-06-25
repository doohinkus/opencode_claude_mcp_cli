import asyncio
import sys
import os
from dotenv import load_dotenv
from contextlib import AsyncExitStack

from mcp_client import MCPClient
from core.claude import Claude
from core.opencode_provider import OpenCodeProvider

from core.cli_chat import CliChat
from core.cli import CliApp

load_dotenv()

provider_name = os.getenv("PROVIDER", "claude")


async def main():
    if provider_name == "claude":
        claude_model = os.getenv("CLAUDE_MODEL", "")
        anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "")
        assert claude_model, "CLAUDE_MODEL is required"
        assert anthropic_api_key, "ANTHROPIC_API_KEY is required"
        provider = Claude(model=claude_model)
    else:
        model = os.getenv("OPENCODE_MODEL", "big-pickle")
        provider = OpenCodeProvider(model=model)

    server_scripts = sys.argv[1:]
    clients = {}

    command, args = (
        ("uv", ["run", "mcp_server.py"])
        if os.getenv("USE_UV", "0") == "1"
        else ("python", ["mcp_server.py"])
    )

    async with AsyncExitStack() as stack:
        doc_client = await stack.enter_async_context(
            MCPClient(command=command, args=args)
        )
        clients["doc_client"] = doc_client

        for i, server_script in enumerate(server_scripts):
            client_id = f"client_{i}_{server_script}"
            client = await stack.enter_async_context(
                MCPClient(command="uv", args=["run", server_script])
            )
            clients[client_id] = client

        chat = CliChat(
            doc_client=doc_client,
            clients=clients,
            provider=provider,
        )

        cli = CliApp(chat)
        await cli.initialize()
        await cli.run()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())
