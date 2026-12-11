"""Command-line interface for devbox-kit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import tools
from .server import create_server


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_json(args: argparse.Namespace) -> int:
    raw = sys.stdin.read() if args.input == "-" else args.input
    res = tools.format_json(raw, sort_keys=args.sort_keys, minify=args.minify)
    if not res["valid"]:
        print(f"Invalid JSON: {res['error']}", file=sys.stderr)
        return 1
    print(res["output"])
    return 0


def cmd_regex(args: argparse.Namespace) -> int:
    res = tools.test_regex(args.pattern, args.text, args.flags)
    _print_json(res)
    return 0 if res["valid"] else 1


def cmd_jwt(args: argparse.Namespace) -> int:
    res = tools.decode_jwt(args.token)
    _print_json(res)
    return 0 if res["valid"] else 1


def cmd_cron(args: argparse.Namespace) -> int:
    res = tools.cron_next_runs(args.expression, count=args.count)
    if not res["valid"]:
        print(f"Invalid cron: {res['error']}", file=sys.stderr)
        return 1
    print(f"Schedule: {res['description']}")
    for ts in res["next_runs"]:
        print(f"  - {ts}")
    return 0


def cmd_encode(args: argparse.Namespace) -> int:
    res = tools.encode_decode(args.mode, args.text)
    if not res["valid"]:
        print(f"Error: {res['error']}", file=sys.stderr)
        return 1
    print(res["output"])
    return 0


def cmd_hash(args: argparse.Namespace) -> int:
    hashes = tools.compute_hashes(args.text)
    if args.algo == "all":
        _print_json(hashes)
    else:
        print(hashes[args.algo])
    return 0


def cmd_uuid(args: argparse.Namespace) -> int:
    res = tools.generate_ids(count=args.count)
    for item in (res["tokens"] if args.token else res["uuids"]):
        print(item)
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    left = Path(args.left).read_text(encoding="utf-8")
    right = Path(args.right).read_text(encoding="utf-8")
    res = tools.unified_diff(left, right, left_label=args.left, right_label=args.right)
    if res["identical"]:
        print("Files are identical.")
    else:
        print(res["diff"], end="")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    server = create_server(host=args.host, port=args.port)
    print(f"devbox-kit Web Studio running at http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devbox",
        description="Zero-dependency offline developer utility studio (CLI + Web UI).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_json = sub.add_parser("json", help="Format, validate, or minify JSON")
    p_json.add_argument("input", help="JSON string or '-' to read from stdin")
    p_json.add_argument("--sort-keys", action="store_true", help="Sort object keys alphabetically")
    p_json.add_argument("--minify", action="store_true", help="Minify output")
    p_json.set_defaults(func=cmd_json)

    p_re = sub.add_parser("regex", help="Test a regular expression against text")
    p_re.add_argument("pattern", help="Regex pattern")
    p_re.add_argument("text", help="Target text")
    p_re.add_argument("--flags", default="", help="Flags: i (ignorecase), m (multiline), s (dotall)")
    p_re.set_defaults(func=cmd_regex)

    p_jwt = sub.add_parser("jwt", help="Decode and inspect a JWT locally")
    p_jwt.add_argument("token", help="JWT string")
    p_jwt.set_defaults(func=cmd_jwt)

    p_cron = sub.add_parser("cron", help="Explain a 5-field cron expression and list next UTC runs")
    p_cron.add_argument("expression", help="5-field cron expression (e.g. '0 9 * * 1-5')")
    p_cron.add_argument("--count", type=int, default=5, help="Number of upcoming runs (default: 5)")
    p_cron.set_defaults(func=cmd_cron)

    p_enc = sub.add_parser("encode", help="Base64 or URL encode/decode")
    p_enc.add_argument("mode", choices=["b64-encode", "b64-decode", "url-encode", "url-decode"])
    p_enc.add_argument("text", help="Input text")
    p_enc.set_defaults(func=cmd_encode)

    p_hash = sub.add_parser("hash", help="Compute cryptographic digests (sha256, sha512, sha1, md5)")
    p_hash.add_argument("algo", choices=["sha256", "sha512", "sha1", "md5", "all"])
    p_hash.add_argument("text", help="Input text")
    p_hash.set_defaults(func=cmd_hash)

    p_uuid = sub.add_parser("uuid", help="Generate UUID v4 values or secure hex tokens")
    p_uuid.add_argument("--count", type=int, default=1, help="How many to generate (default: 1)")
    p_uuid.add_argument("--token", action="store_true", help="Generate secure hex tokens instead of UUIDs")
    p_uuid.set_defaults(func=cmd_uuid)

    p_diff = sub.add_parser("diff", help="Compute unified diff between two files")
    p_diff.add_argument("left", help="Original file path")
    p_diff.add_argument("right", help="Modified file path")
    p_diff.set_defaults(func=cmd_diff)

    p_serve = sub.add_parser("serve", help="Launch the offline Web UI studio")
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_serve.add_argument("--port", type=int, default=8090, help="Bind port (default: 8090)")
    p_serve.set_defaults(func=cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
