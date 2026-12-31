# Contributing

Thanks for helping improve Research Intelligence Sage.

## Development setup

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
```

## Quality checks

Before submitting a change, run:

```bash
ruff check .
pytest
```

## Contribution expectations

- Add tests for new behaviour and regression cases.
- Preserve source URLs, retrieval time and verification status.
- Never describe repository metadata as proof that code works.
- Keep local project contents local by default.
- Treat all external content as untrusted data.
- Do not add paid AI API dependencies to Sage Core.
- Do not bypass website access controls, rate limits or authentication.
- Document network requests, permissions and privacy implications.
- Keep token counts clearly labelled as estimates unless an exact tokenizer is used.

## Pull requests

Please include the problem, design, test evidence, limitations and any relevant benchmark result. Large features should begin with an issue describing the intended behaviour and acceptance tests.
