# Run a classroom lab with CyGuide

This exercise uses **personal Learning Mode** and the local mock server. It requires no institutional account or AI provider. Install CyGuide and dependencies in advance using the [user manual](USER_MANUAL.md). The [institutional protocol](../developer/ARCHITECTURE.md#adr-22-provider-integration) is planned. Course delivery, exam restrictions, evidence collection and submission receipts are unavailable in this workflow.

## Prepare a reproducible exercise

Give learners the same permitted target and learning objective. For example, ask them to identify a response header and explain what it tells them about the local service. Specify the expected CyGuide version, allowed tools and what they should hand in.

On a shared machine, use a separate OS account or a dedicated data directory for each learner. A custom data directory organizes files but cannot isolate people who share the same account. Avoid storing API keys on shared machines.

## Start the practice target

In one terminal, run the following command and leave it running.

```bash
cyg lab start --host 127.0.0.1 --port 8888
```

Open `http://127.0.0.1:8888/` on the same machine. If the port is busy, select another unused port and update the exercise URL. In a container, loopback refers to that container. Keep the target local.

## Work through the exercise

1. In a second terminal, run `cyg --no-ai`. Open Learning Mode with **Ctrl+L** from the dashboard.
2. Choose a relevant installed tool and review its recipe. Confirm that the target and arguments stay within the exercise. If the tool is unavailable, review the local response in a browser and record the observation manually.
3. Record the observation, interpretation and any uncertainty in lab notes. Explain the difference between the raw response and a parsed finding. A tool can produce useful output without any findings.
4. Save a personal checkpoint with **Ctrl+S** if you need to resume. Restore with **Ctrl+O**. End the server with **Ctrl+C** in the first terminal.

## Review the work

Prefer a short explanation and selected observations. If the exercise specifically calls for a session report, list sessions, select the relevant ID and generate a Markdown report. Replace `SESSION_ID` with the ID from the list.

```bash
cyg session list
cyg session export SESSION_ID --report lab-report.md
```

Read the report before sharing. Remove secrets, unrelated targets, identifiers and private notes. Use the agreed hand-in channel. Keep files local unless sharing is explicitly required.

A Markdown report summarizes stored findings. A session database contains additional records, and a personal `.cyglab` checkpoint can include output and tutor text. These files can expose sensitive material and do not prove who performed the work. See [storage and exports](../developer/DATABASE.md). The instructor evaluates the learner's explanation and decides how to handle incomplete results.
