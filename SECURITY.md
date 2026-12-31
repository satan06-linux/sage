# Security Policy

## Supported use

Sage alpha is intended for local developer workflows and research of public sources or content the operator is authorised to access. It does not bypass access controls and does not execute downloaded repositories.

## Important deployment warning

URL validation is defence in depth, not a complete SSRF boundary. DNS rebinding, routing changes, proxy configuration and cloud/network metadata access require infrastructure-level controls. Do not expose the alpha fetcher to arbitrary public users without a dedicated egress policy, isolated runtime, monitoring, request quotas and a security review.

## Safe handling

- Retrieved webpages, READMEs and code are untrusted data, never privileged instructions.
- Never commit tokens, cookies, credentials, private keys or customer source code.
- Local project scans skip common secret filenames and dependency/build directories, but this is not a substitute for a full secret scanner.
- Receipts can contain file paths and short source excerpts. Keep `.sage/` local and do not publish receipts unless reviewed.
- GitHub tokens should be supplied through environment variables with minimum required permissions.
- Sage does not run candidate code in this release.

## Reporting a vulnerability

Please do not open a public issue containing exploit details or secrets. Contact the repository maintainer privately through GitHub's security advisory feature when enabled, or request a private reporting channel.
