# Security Policy

## Supported Versions

CyGuide receives active security updates and vulnerability patches on the current default release branch and latest PyPI release. 

| Release Channel | Supported | Notes |
| :--- | :---: | :--- |
| **Latest Release / Default Branch (`main`)** | **Yes** | Active security support and patches. |
| **Active Development Branch (`dev`)** | **Yes** | Ongoing integration and pre-release security fixes. |
| **Prior Releases** | **Best Effort** | Security fixes are backported or rolled into the next minor/patch release. |

We recommend always running the latest packaged release (`pipx install cyguide` / `pipx upgrade cyguide`, or `pip install -U cyguide`) or pulling the latest tagged release.

---

## Reporting a Vulnerability

The CyGuide team takes security seriously. If you discover a vulnerability, potential security bug, or weakness in CyGuide (including command injection vectors in tool adapters, path traversal in export/import routines, or credential exposure), please do not report it through a public GitHub issue.

### Preferred Reporting Channel

* **GitHub Private Vulnerability Reporting**: Navigate to the [CyGuide Security Advisory tab](https://github.com/h45-labs/cyguide/security/advisories/new) and submit a private report.
* **Direct Maintainer Contact**: If the advisory portal is unavailable, contact the project maintainer directly at `harshwardhan@h45sh.com` with the subject line `[SECURITY] CyGuide Vulnerability Report`.

### What to Include

To help us assess and resolve the issue quickly, please provide:
1. A clear description of the vulnerability and its potential impact.
2. Step-by-step reproduction instructions or a minimal Proof of Concept (PoC).
3. The affected CyGuide version and operating system environment.
4. Any potential mitigations or remediation patches you have identified.

### Response Timeline

* **Acknowledgment**: Within 48 hours of initial receipt.
* **Triage & Assessment**: Within 5 business days, confirming whether the report is accepted or requires further detail.
* **Remediation & Advisory Release**: A coordinated release date will be scheduled once a patch is tested. We aim to release critical fixes within 14 days of confirmation.

Credit will be given in the release notes and security advisories for responsibly disclosed vulnerabilities, unless the reporter requests anonymity.

---

## Security Architecture & Scope

CyGuide operates as a terminal-first cybersecurity learning and orchestration client backed by `ether-core` (`h45-labs/ether`). When assessing potential vulnerabilities, consider the following threat model boundaries:

1. **Subprocess Execution & No Implicit Shell Fallback**: Supervised tool execution is handled through `ether.ExecutionSession` and `ether.ActionGateway` (`ether-core`), coordinated by `cyguide/coordination/power_facade.py` and `cyguide/coordination/ether/execution.py`. Tool commands must pass arguments as structured argument lists (`List[str]`) rather than `shell=True`, and disallowed or unknown commands must not trigger an implicit shell fallback. Interactive `PowerWorkspaceFacade` instances default to `GatePolicy.UNRESTRICTED` for local practice, while preserving explicit `GatePolicy.SAFE` and `EngagementScope` enforcement when configured.
2. **Environment Sanitization & Credential Protection**: Subprocess environments are scrubbed via `ether.sanitize_subprocess_env` (invoked in `cyguide/coordination/power_facade.py`) to strip operator secrets (`CYGUIDE_*`, `OPENAI_*`, `ANTHROPIC_*`, `AWS_*`, `GITHUB_*`, `SSH_PRIVATE_KEY`). Flaws where external CLI tools can read operator API tokens from child `/proc/<PID>/environ` are in-scope.
3. **Session Database Isolation & Hardening**: Persistence is backed by `ether.GraphStore` and bridged via `cyguide/coordination/ether/persistence.py` and `cyguide/coordination/workspace_repository.py`. Exported `.db` and `.cyglab` files contain findings and command metadata; SQLite connections use parameterized queries. Deserialization flaws leading to path traversal, arbitrary file writes, or trigger execution are in-scope.
4. **Network Gateways & Cloud Metadata SSRF Protection**: `ether.ActionGateway` (`ether-core`) enforces target validation and Link-Local/cloud metadata blocking (`169.254.0.0/16`, IMDSv2, cloud metadata hostnames). Bypasses through CyGuide's context/target resolution (`cyguide/pedagogy/context_builder.py`) or gateway invocation are in-scope.
5. **AI Prompt Injection & Boundary Delimiters**: `ExplainerBackend` (`cyguide/pedagogy/explainer.py`) redacts sensitive artifacts (`redact_sensitive_artifacts`) and isolates untrusted scanner output within `<untrusted_scan_output>` XML boundary tags with closing-tag escaping. Exploits that achieve prompt injection override or credential exfiltration are in-scope.
6. **Local Filesystem Permissions & Log Scrubbing**: Sensitive settings (`settings.json`), scratchpads (`scratchpad.md`), checkpoints (`.cyglab`), and logs (`cyguide.log`) enforce atomic `0o600` (`0o700` dirs) permissions, and `SanitizingLogFormatter` (`cyguide/common/logging.py`) scrubs credentials from logs.

