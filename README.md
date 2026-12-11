# devbox-kit

**Zero-dependency offline developer utility studio** — a fast dark-mode Web Workbench and Python 3.10+ CLI for the tools developers use every day, with **zero external dependencies** and **100% local execution** so sensitive tokens and payloads never leave your machine.

## Included Tools
- **JSON Studio** — Format, validate with line/column errors, sort keys, and minify JSON.
- **Live Regex Tester** — Real-time match highlighting, flags (`i`, `m`, `s`), and capture group inspection.
- **JWT Inspector** — Locally decode headers, payload claims, and `iat`/`exp`/`nbf` expiration timestamps.
- **Cron Schedule Explainer** — Validate 5-field cron expressions and compute the next upcoming UTC runs.
- **Encode, Hash & IDs** — Base64 & URL encode/decode, SHA-256/SHA-512/SHA-1/MD5 hashing, UUID v4, and secure hex tokens.
- **Text & JSON Diff** — Clean line-by-line unified diff comparison.

## Quickstart

### 1. Launch the Offline Web Studio
```bash
python3 -m devbox_kit serve --port 8090
```
Open `http://127.0.0.1:8090` in your browser.

### 2. Use the CLI
```bash
# Format and sort JSON
python3 -m devbox_kit json '{"b":1,"a":2}' --sort-keys

# Test a regular expression
python3 -m devbox_kit regex '(\w+)@(\w+\.\w+)' 'Contact alice@example.com'

# Decode a JWT locally
python3 -m devbox_kit jwt eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

# Preview the next 5 cron runs
python3 -m devbox_kit cron '0 9 * * 1-5' --count 5

# Compute cryptographic hashes
python3 -m devbox_kit hash sha256 'hello world'

# Generate UUIDs or secure random hex tokens
python3 -m devbox_kit uuid --count 3
python3 -m devbox_kit uuid --token --count 2

# Diff two files
python3 -m devbox_kit diff old.json new.json
```

### 3. Install as a Console Command (Optional)
```bash
pip install -e .
devbox serve --port 8090
```

## Running Tests
```bash
python3 -m unittest discover -s tests -v
```

## Architecture
- `devbox_kit/tools.py` — Pure Python standard-library engines for all 6 utilities.
- `devbox_kit/cli.py` — `argparse` CLI supporting piping (`-` stdin) and scriptable output.
- `devbox_kit/server.py` — Lightweight `ThreadingHTTPServer` serving the static studio and `/api/tool` endpoint.
- `devbox_kit/static/index.html` — Self-contained offline dark-mode web workbench.

## License
MIT
