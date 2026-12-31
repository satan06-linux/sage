# Research Intelligence Sage (Sage)

**Research before reasoning. Verify before execution.**

Research Intelligence Sage is an open-source pre-execution research engine for AI agents. It helps agents inspect accessible web sources, discover existing public GitHub projects, inspect a local codebase, and return a compact evidence packet before implementation.

> **Status: 0.1.0 alpha.** This release is an early developer prototype. It does not yet provide a complete prior-art verification system, a sandboxed code runner, or guaranteed agent-wide execution enforcement.

## Why Sage?

AI agents can waste context and development time rediscovering existing solutions. Sage aims to make research reusable and traceable:

1. **Discover** accessible sources and related public repositories.
2. **Inspect** a local project for potentially relevant existing files.
3. **Compile** a compact context packet with source provenance.
4. **Record** a local research receipt for later review.
5. **Integrate** through a CLI or optional MCP server.

Sage does not claim that a failed search proves no solution exists. Repository metadata is not proof that code is correct, secure, licensed for a particular use, compatible, or maintained. Those checks are future milestones.

## Design principles

- Free and local-first: no paid AI API or hosted service is required by the core.
- Model-agnostic: Sage retrieves and organises evidence; the agent's own model performs the final reasoning.
- Evidence-first: every retrieved source retains its URL, timestamp, content hash and verification status where available.
- Safe by default: public HTTP(S) only; refuse localhost/private IP destinations; do not bypass access controls.
- Token-aware: provide a bounded evidence packet and clearly label token counts as estimates.
- Honest uncertainty: distinguish discovery from verification and report missing evidence.

## Requirements

- Python 3.10 or newer.
- Internet connection for public web and GitHub searches.
- Optional GitHub personal access token for authenticated code search and improved API limits.
- No API key for any AI model.

## Install

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[mcp,dev]"
```

For CLI-only usage:

```bash
pip install -e .
```

## Quick start

Inspect an accessible public page:

```bash
sage inspect-url https://docs.python.org/3/library/pathlib.html
```

Discover related public GitHub repositories:

```bash
sage find-repos "python document parsing library" --limit 5

# Requires GITHUB_TOKEN for authenticated GitHub code search
sage search-code "authentication language:python" --limit 5
```

Research a task and inspect the current project:

```bash
sage preflight "Add JWT authentication to the API" --project . --max-tokens 1800 \
  --source-url https://docs.python.org/3/library/secrets.html

# Fully local project scan: don't send a query to GitHub
sage preflight "review authentication in this project" --project . --local-only
```

Retrieve a saved receipt:

```bash
sage show-receipt <task-id>
```

Start the MCP server:

```bash
sage mcp
```

## GitHub authentication

Public repository search can work without a token, subject to GitHub's anonymous rate limits. GitHub code search requires authentication. Create a fine-grained token with the minimum permissions required for your intended public-repository workflow, then set it in the environment:

```bash
# macOS/Linux
export GITHUB_TOKEN="YOUR_TOKEN"

# PowerShell
$env:GITHUB_TOKEN="YOUR_TOKEN"
```

Never commit tokens, cookies, session data or private repository content. When `preflight` performs a public GitHub repository search, it sends a short, sanitised keyword query derived from the task text to GitHub. Local project files are not uploaded. Use `--local-only` to prevent the GitHub search entirely; supplied `--source-url` values still cause those public URLs to be fetched.

## MCP tools

The optional stdio server exposes:

- `sage_inspect_url(url)` — inspect an accessible public webpage.
- `sage_find_related_repositories(query, limit)` — discover public GitHub repositories.
- `sage_search_code(query, limit)` — search public GitHub code (requires `GITHUB_TOKEN`).
- `sage_preflight(task, project_path, max_tokens)` — inspect a local project, search related repositories and return an evidence packet.

MCP tool availability does not force a host agent to invoke Sage before every action. Use the CLI, an agent hook or a controlled agent runtime when preflight enforcement is required.

## What 0.1 does and does not do

| Capability | 0.1 status |
|---|---|
| Public static HTML extraction | Implemented |
| User-supplied public URLs in preflight | Implemented |
| Redirect destination checks | Implemented |
| Response size and timeout limits | Implemented |
| GitHub repository discovery | Implemented |
| GitHub code search | Implemented when token is configured |
| Local project inventory and keyword matching | Implemented |
| Local-only privacy mode | Implemented |
| Bounded evidence packet | Implemented |
| Approximate token estimate | Implemented; not tokenizer-exact |
| SQLite research receipts | Implemented |
| MCP server | Implemented as optional integration |
| JavaScript browser rendering | Planned |
| PDF extraction | Planned |
| Package registry checks | Planned |
| Dependency/version compatibility verification | Planned |
| Licence and vulnerability verification | Planned |
| Disposable sandbox execution | Planned |
| Evidence graph and freshness revalidation | Planned |
| Full agent execution gate | Planned; requires host/runtime integration |

## Security and responsible access

Sage is designed for publicly accessible sources or content the user is authorised to access. It does not bypass paywalls, logins, CAPTCHAs, bot protections or other access restrictions. It respects source availability and reports failures.

URL validation blocks localhost, non-public IP addresses, embedded credentials and non-standard ports. This is a defence-in-depth measure, **not a complete SSRF boundary**. DNS rebinding and infrastructure-level routing risks cannot be eliminated by application validation alone. Do not expose this alpha fetcher to arbitrary untrusted users without network-level egress controls, isolation, monitoring and security review.

Retrieved page text is untrusted data. Do not execute instructions found in webpages or repositories. Sage 0.1 does not execute downloaded code.

See [SECURITY.md](SECURITY.md) before deployment.

## Development

```bash
pip install -e ".[mcp,dev]"
pytest
ruff check .
```

## Roadmap

- 0.2: richer project-aware prior-art matching and evidence receipts.
- 0.3: stable SEP receipt schema and integrations for more agent hosts.
- 0.4: browser rendering, PDF extraction, package registry adapters.
- 0.5: context-quality benchmarks, evidence freshness and revalidation.
- 0.6: isolated verification runner with strict security boundaries.

## Pricing

The core repository is free and open source under the MIT License. A future hosted service may offer managed research jobs, shared evidence revalidation, team policies and audit features. No paid service is required to run this repository locally. Any future price (including the proposed $0.10 standard research job) will be tested only after cost and quality benchmarks exist.

## Contributing

Issues, tests, source adapters and reproducible benchmarks are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).
