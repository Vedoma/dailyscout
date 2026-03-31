# Security Policy

## Supported Versions

| Version | Supported          |
|---------|--------------------|
| latest  | :white_check_mark: |

As Daily Scout is pre-1.0, only the latest version on `main` receives security
updates. Once stable releases begin, this table will expand.

## Reporting a Vulnerability

**Please do not open a public GitHub issue for security vulnerabilities.**

Instead, report vulnerabilities through one of these channels:

1. **GitHub Security Advisories (preferred)**
   Navigate to the [Security Advisories](https://github.com/Vedoma/dailyscout/security/advisories/new)
   page and submit a private report.

2. **Email**
   Send details to **security@vedoma.tech** with the subject line
   `[dailyscout] Vulnerability Report`.

### What to Include

- Description of the vulnerability
- Steps to reproduce or proof of concept
- Affected component(s) and version(s)
- Potential impact assessment
- Suggested fix (if any)

### Response Timeline

| Stage | Target |
|-------|--------|
| Initial acknowledgement | 48 hours |
| Triage and severity assessment | 5 business days |
| Fix for critical/high severity | 14 days |
| Fix for medium/low severity | 30 days |

We will keep you informed of progress and may ask for additional information.

### Scope

The following are **in scope**:

- Code in the `src/` directory (core pipeline, adapters, plugins)
- CI/CD configuration (`.github/workflows/`)
- Dependency vulnerabilities
- Configuration handling and secret management

The following are **out of scope**:

- Vulnerabilities in upstream dependencies (report to the upstream project)
- Social engineering attacks
- Denial-of-service attacks against the project infrastructure

## Disclosure Policy

We follow coordinated disclosure. Once a fix is available, we will:

1. Release a patched version
2. Publish a GitHub Security Advisory
3. Credit the reporter (unless anonymity is requested)

## Security Best Practices for Users

- Never commit API keys or secrets to version control
- Use environment variables for all credentials (see `config.example.json`)
- Keep dependencies up to date (Dependabot is enabled on this repository)
- Review feed sources before adding them to your configuration
