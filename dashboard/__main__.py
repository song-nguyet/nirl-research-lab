"""Entry point: python -m dashboard [--host H] [--port P]"""
import argparse
import os


def main() -> None:
    ap = argparse.ArgumentParser(prog="nirl-dashboard")
    ap.add_argument("--host", default=os.environ.get("NIRL_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int,
                    default=int(os.environ.get("NIRL_PORT", "8765")))
    args = ap.parse_args()
    import uvicorn
    uvicorn.run("dashboard.app:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
