#!/usr/bin/env python3
"""
Entry point to run the Medicine Dose Tracker server with automatic port detection.
"""
import socket
import argparse
import uvicorn


def is_port_available(port: int, host: str = "127.0.0.1") -> bool:
    """Checks if a network port is free."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def find_free_port(start_port: int = 8000, max_attempts: int = 10, host: str = "127.0.0.1") -> int:
    """Finds the next available port starting from start_port."""
    for port in range(start_port, start_port + max_attempts):
        if is_port_available(port, host):
            return port
    return start_port


def main():
    parser = argparse.ArgumentParser(description="Run Medicine Dose Tracker server.")
    parser.add_argument(
        "-p", "--port",
        type=int,
        default=None,
        help="Port to run the server on (default: auto-detect free port starting at 8000)"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Host interface to bind to (default: 127.0.0.1)"
    )
    args = parser.parse_args()

    port = args.port
    if port is None:
        port = find_free_port(8000, host=args.host)

    print("=" * 60)
    print(f"💊 Medicine Dose Tracker Web Server")
    print(f"🌐 Running on: http://{args.host}:{port}")
    print("=" * 60)

    uvicorn.run("src.app:app", host=args.host, port=port, reload=True)


if __name__ == "__main__":
    main()
