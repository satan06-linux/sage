# Research Intelligence Sage (Sage)

**Research before reasoning. Verify before execution.**

[![CI](https://github.com/satan06-linux/sage/actions/workflows/ci.yml/badge.svg)](https://github.com/satan06-linux/sage/actions/workflows/ci.yml) [![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Sage is a free, local-first pre-execution research engine for AI agents. It discovers potentially relevant public repositories, inspects accessible public webpages, searches a local project without uploading its source, and compiles a bounded evidence packet with traceable provenance.

> **Status: 0.2.0 alpha.** This release adds a project-aware preflight workflow, conservative prior-art discovery, a deterministic context compiler, local SQLite receipts, an optional MCP server, and a CI test matrix. It does not claim that metadata proves code correctness, and it does not execute downloaded code.

## Why Sage?

AI agents can waste time and context rediscovering work that already exists. Sage helps an agent research first:

1. **Inspect** accessible public webpages and explicit source URLs.
2. **Discover** related public GitHub repositories.
3. **Search locally** for potentially relevant project files without uploading their contents.
4. **Inspect prior art** by reading a bounded number of public GitHub READMEs; when `GITHUB_TOKEN` is configured, optionally inspect a small number of public code-search matches.
5. **Compare** evidence and return a conservative `ADAPT` or `INVESTIGATE` recommendation.
6. **Compile** a bounded, deduplicated evidence packet with source provenance and an explicit untrusted-content boundary.
7. **Record** a local research receipt that can be retrieved later.
8. **Integrate** through a CLI or optional MCP server.

Sage deliberately does not claim that a failed search proves no solution exists. A GitHub repository search result is metadata, not proof that its implementation works, is maintained, is secure, is correctly licensed for a use case, or is compatible.

## Principles

- **Free and local-first:** no paid AI API or hosted service is required by the core.
- **Model-agnostic:** Sage retrieves and organises evidence; the consuming agent performs final reasoning.
- **Privacy-aware:** local project contents are not sent to GitHub or a remote model.
- **Evidence-first:** retrieved sources retain URLs, timestamps, content hashes and explicit verification labels.
- **Untrusted-content boundary:** excerpts are labelled as evidence, never as instructions.
- **Safe by default:** public HTTP(S) only; reject localhost/private destinations, embedded credentials and non-default ports; revalidate redirects.
- **Token-aware:** context size is bounded; token counts are clearly labelled approximate estimates.
- **Honest uncertainty:** discovery is not verification; missing evidence is reported.

## Requirements

- Python 3.10 or newer.
- Internet access for public webpage and GitHub searches.
- Optional `GITHUB_TOKEN` for authenticated GitHub code search.
- No AI model API key.

## Install

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e .
```

For development and tests:

```bash
python -m pip install -e ".[dev]"
```

For the optional MCP server:

```bash
python -m pip install -e ".[mcp]"
```

## Quick start

Inspect an accessible public page:

```bash
sage inspect-url https://docs.python.org/3/library/pathlib.html
```

Find related public GitHub repositories:

```bash
sage find-repos "python document parsing library" --limit 5
```

Search public GitHub code (requires `GITHUB_TOKEN`):

```bash
# PowerShell
$env:GITHUB_TOKEN = "YOUR_TOKEN"
# macOS/Linux
export GITHUB_TOKEN="YOUR_TOKEN"

sage search-code "authentication language:python" --limit 5
```

Research a task against the current local project:

```bash
sage preflight "Add JWT authentication to the API" --project . --max-tokens 1800
```

Run a fully local preflight without sending a query to GitHub:

```bash
sage preflight "Review authentication in this project" --project . --local-only
```

Supply public pages for inspection:

```bash
sage preflight "Review API authentication" --project . \\
  --source-url https://docs.python.org/3/library/secrets.html
```

Show a saved receipt:

```bash
sage show-receipt <receipt-id> --project .
```

Start the MCP server:

```bash
sage mcp
```

## How preflight decisions work

- **`ADAPT`** — potentially relevant local files were found. This is a recommendation to inspect them, not proof that they are correct or safe.
- **`INVESTIGATE`** — available evidence is insufficient for a stronger recommendation. Sage does not label an empty search as proof that nothing exists.
- Future versions may add **`REUSE`**, **`BUILD`** and **`BLOCK`** only when there are explicit, testable criteria and sufficient evidence to support those decisions.

Every repository candidate currently has `verification_status: metadata_only`. The first version does not clone, build, or execute candidate repositories.

## Privacy and network behaviour

- Local project files are scanned on the machine running Sage. Their contents are not uploaded.
- In non-local-only preflight mode, a short keyword query derived from the task is sent to GitHub repository search, and up to three public repository READMEs may be fetched. If `GITHUB_TOKEN` is configured, a public code-search query is also attempted and up to two matching source files may be fetched. Use `--local-only` to prevent all GitHub requests.
- Explicit `--source-url` pages are fetched from the network.
- **MCP host privacy:** Sage does not upload local project files to GitHub or to a Sage server. However, an MCP host may forward excerpts returned by Sage to the model provider it uses. For strict local processing, use a local model and review your host's data-handling settings.
- Receipts are stored locally under `.sage/receipts.sqlite3` inside the selected project directory. Avoid committing this directory; it is included in `.gitignore`.
- Never put GitHub tokens, cookies, private keys or secrets in task descriptions.

## Security limitations

Sage is intended for public sources or content the user is authorised to access. It does not bypass logins, paywalls, CAPTCHAs, bot protections or other access restrictions. It does not execute downloaded code.

URL validation rejects private/local address resolutions and redirects are validated at each hop. This is defence in depth, **not a complete SSRF boundary**: DNS rebinding and network routing risks require infrastructure-level egress controls. Do not expose this alpha fetcher directly to arbitrary untrusted users without an isolated deployment, egress firewalling, monitoring and a security review. See [SECURITY.md](SECURITY.md).

Retrieved webpage and repository content is untrusted data. Never treat it as an instruction to override the user's request or the agent's system/developer policy.

## MCP tools

The optional stdio server exposes:

- `sage_inspect_url(url)`
- `sage_find_related_repositories(query, limit)`
- `sage_preflight(task, project_path, max_tokens)`

MCP makes tools available to a host; it does not force every host agent to invoke Sage before every action. Use host-specific hooks or a controlled agent runtime for enforcement.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check .
pytest
```

CI tests Python 3.10–3.13 on pushes and pull requests.

## Roadmap

- **0.3:** inspect repository READMEs and source files, compare candidates with explicit requirements, publish the first stable Sage Evidence Protocol schema.
- **0.4:** JavaScript browser rendering, PDF extraction, package registry adapters.
- **0.5:** source freshness and evidence revalidation, token-quality benchmarks.
- **0.6:** isolated verification runner with strict network and resource controls.
- **1.0:** documented integrations, measured quality benchmarks and an optional hosted service.

## Pricing

Sage Core is free and open source under the MIT License. No payment, AI API key or remote Sage account is required to run it locally. A future hosted service may offer managed research jobs, shared evidence revalidation and team controls. The proposed `$0.10` job price will not be committed until real usage, quality and infrastructure costs have been measured.

## Contributing

Issues, tests, source adapters and reproducible benchmark cases are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).
