from __future__ import annotations

import argparse
import os

from clause_mcp.server import create_server, local, remote
from src import config


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="clause-review-mcp", description="MCP server for the Clause Review classifier.")
    parser.add_argument("--url", default=config.MCP_SERVICE_URL,
                        help="review service URL (default: CLAUSE_REVIEW_URL, else the live Cloud Run service)")
    parser.add_argument("--local", action="store_true", default=os.environ.get("CLAUSE_REVIEW_LOCAL") == "1",
                        help="run the models in this process instead of calling the service (needs the trained artifacts)")
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    server = create_server(local() if args.local else remote(args.url.rstrip("/")))
    if args.transport == "stdio":
        server.run("stdio")
    else:
        server.run("streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
