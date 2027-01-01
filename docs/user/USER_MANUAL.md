# CyGuide User Manual

Use Learning Mode to explore a tool and Power Mode for independent practice. This manual follows the development checkout with Ether. Released packages and container images may differ. Check `cyg --version` and `cyg --help` on your system.

You can learn and practise without an account or AI subscription. The [classroom guide](ACADEMIC_LAB_GUIDE.md) uses the same personal features.

## 0. Installation & Setup

### Published package

Use `pipx install cyguide` for an isolated command or `python -m pip install cyguide` in an existing virtual environment. The [release checks](../developer/ROADMAP.md#integration-and-rollback) distinguish the published dependency from the pinned source used below.

### Development checkout

Use Python 3.11 or 3.12 and uv. Run these commands from a new directory.

```bash
git clone --branch dev https://github.com/h45-labs/cyguide.git
cd cyguide
uv sync --extra dev
source .venv/bin/activate
cyg --help
cyg doctor
```

### Personal Home

Run `uv run cyg` from the checkout or `cyg` after installation. On first launch, press **Enter** to explore the tool catalogue. **Explore Tools** groups learning tools by category. Select a category to filter the catalogue, or choose **Browse all**. Home shows registered learning tools, active workspaces and active Practice sessions on one line. On narrow screens, WS means workspaces. A dash means a source was unavailable.

On later launches, **Resume** opens the latest available tool or active Practice session. Home skips tools that have been removed and sessions that have been archived. Press **Enter** to resume, or choose **Learn**, **Courses** or **Practice** to start somewhere else.

Use **Tab** and **Shift+Tab** to move between controls. From **Explore Tools**, press **Right** to reach **Recent Sessions**. Below 80 columns the lists stack, so move down past **Browse all** instead. Returning from Settings or Help restores your place. If a session disappears, Home selects a nearby entry.

When Practice jobs are queued or running, press **Up** from the main buttons and **Enter** to open the job queue in the most recently used session with active jobs.

**Recent Sessions** shows up to five entries. Choose **View all sessions** for older work. Home saves tool names, selected recipe names, session IDs, opening times and sidebar visibility in your local preferences. Older practice sessions use their creation time. Resuming never reruns a command.

- Press **L** for Learn, **C** for Courses when available, or **P** for Practice. **Esc** backs up one screen at a time.
- Use **Tab** between controls and the arrow keys inside lists. Press **Enter** on a category to filter the catalogue or on a recent session to reopen it.
- Press **S** for Settings, **F1** for Help or **Q** to quit. At 110 columns or wider, **Ctrl+B** toggles the sidebar.
- Drag the divider or use **Alt+[** and **Alt+]** to shrink or expand the sidebar by four columns per keypress. **Ctrl+[** and **Ctrl+]** also work in terminals that distinguish these keys. Home remembers its own width and temporarily narrows the sidebar to keep both panes visible.

### Container

If a published image is available, run `docker run --rm -it ghcr.io/h45-labs/cyguide:latest` for a disposable session. To retain personal files, mount a dedicated directory at `/home/cyguide/.cyguide`. Check the image version and tool availability before a class. Avoid host networking for ordinary practice.

### Tools and dependencies

Run `cyg tool list` to discover Ether integrations, then `cyg tool check NAME` to check the tool you need. A listed adapter may require a separate binary. Install only the required dependencies using your operating system's trusted packages. In a source checkout, review [the dependency helper](../../scripts/install_deps.sh) before using it. Run `./scripts/install_deps.sh --check` for its availability checks.

For a first exercise, follow the [local lab walkthrough](ACADEMIC_LAB_GUIDE.md). Use only explicitly authorized targets. The flags `--offline` and `--no-ai` disable AI calls. They do not disable tool networking.

### Launching & AI Environment Variables

AI is optional. External models may receive tool output. Review the provider and avoid sending private material. Keep keys out of shared shell history and logs.

```bash
# Launch with default centralized database (~/.cyguide/cyguide.db)
cyg

# Launch with a custom data directory or SQLite database
cyg --data-dir ~/.my_cyguide
cyg --db engagement.db

# Local LLM (Ollama)
cyg --ollama --ollama-model llama3

# Cloud LLM environment variables (or configure in-app via Ctrl+P -> Config)
read -rs -p "API key: " CYGUIDE_API_KEY  # Bash
export CYGUIDE_API_KEY
export CYGUIDE_API_TYPE="openai"                    # Options: openai, anthropic
export CYGUIDE_API_BASE="https://api.openai.com/v1" # E.g., OpenRouter, Groq, DeepSeek
export CYGUIDE_API_MODEL="gpt-4o"
```

---

## 1. Getting Started & The Dashboard

In this development checkout, `cyg` opens Home. Click a button, press **L** or **P**, or select with the arrow keys or Tab and press Enter. Press **Q** on Home to quit.

- **Learn** opens the tool catalogue. Select a tool to explore its recipes.
- **Practice** opens the workspace dashboard. Select a session to enter Power Mode.

**Esc** closes a dialog or cancels an edit first. From a lesson or session it returns to the corresponding dashboard. From either dashboard it returns to Home.

The dashboard organizes your investigations into a two-tier hierarchy: **Workspaces** (Projects/Engagements) and **Sessions** (Specific targets or sub-tasks).

```text
┌─────────────────────────┬─────────────────────────────────────────────────┐
│ Workspaces (Ctrl+B)     │ Active Workspace: "Penetration Test Lab"        │
├─────────────────────────┼─────────────────────────────────────────────────┤
│ • Local CTF             │ Sessions:                                       │
│ • Corporate Audit [ACTIVE│ ❯ 10.0.0.1 - Initial Recon (Active: 2 | Closed: 1)│
│ • Staging Environment   │   10.0.0.2 - Web App Assessment                 │
│                         │                                                 │
│ [Ctrl+N] New Workspace  │ Recent Engagement Activity:                     │
│ [Ctrl+S] New Session    │ [14:22] nmap -> Discovered 10.0.0.1:80 (http)   │
│ [F2] Rename | [Ctrl+D]  │ [14:25] gobuster -> Discovered /admin (200 OK)  │
└─────────────────────────┴─────────────────────────────────────────────────┘
```

<p align="center">
  <img src="../../assets/dashboard.png" alt="CyGuide Dashboard Engagement Hub" width="100%">
</p>

### Workspace & Session Management

Drag the right edge of Workspaces or press **Ctrl+[** and **Ctrl+]** to resize it. **Ctrl+B** hides or restores the sidebar. CyGuide remembers your preferred width and limits it when space is tight.

Select a session to see its active jobs and closed tabs. **Discovered Entities** shows the session total and a count for each category. The figures in the workspace header cover all sessions in the workspace.

* **Create a Workspace (`Ctrl+N`)**: Prompts for a unique workspace name to isolate an engagement.
* **Create a Session (`Ctrl+S`)**: Creates an investigation session within the highlighted workspace.
* **Launch Power Mode (`Enter`)**: Opens the advanced multi-tab operator workbench for the selected session.
* **Inline Renaming (`F2`)**: Edit the highlighted workspace or session directly in its row. The cursor starts at the end of the name. Press **Enter** to save or **Esc** to cancel. Names must be unique regardless of case.
* **Organize Sessions (`Ctrl+M`)**: Moves sessions between workspaces without losing graph nodes or execution history.
* **Forensic Archiving (`C` or `Ctrl+A`)**: Marks a session as archived (`CLOSED`), enforcing read-only protections against accidental scans while preserving historical data.
* **Delete Cascade (`Ctrl+D`)**: Enters Delete Mode. Selecting items with `Space` and pressing `Ctrl+D` safely cascades deletions through SQLite while terminating running background processes.

---

## 2. Power Mode for independent practice

Power Mode is an asynchronous terminal IDE designed for multi-target security operations.

<p align="center">
  <a href="../../assets/demo.mp4">
    <img src="../../assets/powermode.png" alt="CyGuide Power Mode Operator Workbench" width="100%">
  </a>
  <br>
  <a href="../../assets/demo.mp4"><b>Watch Power Mode Operator Workbench Video Demonstration (assets/demo.mp4)</b></a>
</p>

### Multi-Tab Job Execution
* **New Tab (`Ctrl+T`)**: Spawns an empty terminal tab.
* **Close Tab (`Ctrl+W`)**: Safely terminates the running process (`SIGTERM`) and closes the tab. The closure is persisted to SQLite so finished tabs stay closed across app reboots.
* **Background Process Kill (`Ctrl+K`)**: Terminates the active tab's command without closing the tab.
* **Tab Navigation (`Ctrl+PageUp` / `Ctrl+PageDown`)**: Cycles horizontally across active terminal tabs.
* **Fork Execution (`Shift+Enter` / `Alt+Enter`)**: Executes the command entered in the prompt in a new terminal tab.

### The Entity Browser & Dynamic Resizing
The left pane displays a physical hierarchy of discovered entities:
```text
Targets
└── 192.168.1.10 (Host)
    ├── 22/tcp (ssh)
    └── 80/tcp (http)
        ├── /index.html (Endpoint)
        └── /admin (Endpoint)
```
* **Dynamic Split-Pane Resizing**: Hover over the vertical border (`│`) between panels and drag with the mouse to resize, or use keyboard shortcuts (`Ctrl+[` / `Ctrl+]` or `Alt+[` / `Alt+]` for left sidebar, `Ctrl+Alt+[` / `Ctrl+Alt+]` for right scratchpad). Sidebars feature smooth fluid resizing with write-behind persistence, automatically remembering custom widths in `~/.cyguide/settings.json`.
* **Universal Variable Injection**: Clicking any entity node in the tree binds context variables to the status bar:
  * `$TARGET`: IP address or domain of the selected host.
  * `$PORT`: Selected port number (e.g. `80`).
  * `$SERVICE`: Service protocol name (e.g. `http`, `ssh`).
* **Global Entity Graph (`Ctrl+G`)**: Toggles between session-isolated entities and a unified, deduplicated entity graph spanning all sessions in the workspace.

### Operator Scratchpad (`Ctrl+N`)
Pressing `Ctrl+N` toggles a docked Markdown notes editor. Notes are auto-saved to `~/.cyguide/scratchpad.md` (with private `0o600` permissions), giving you an immediate place for credential notes and investigation thoughts.

### Smart Command Prompt
The prompt shows the active mode. Press **F3** at the prompt to inspect session variables. Press **Esc** or **F3** to return to your draft. Local network details and the working directory stay out of this view.

The prompt supports dual execution modes:
* **Tool Mode (`>`)**: Parsed through CyGuide's adapter framework. Findings are normalized into the entity graph.
* **Raw Shell Mode (`!`)**: Executes arbitrary terminal commands directly through the system shell.
* **Mode Toggle (`> !` or `! !`)**: Switches between Tool and Shell execution.
* **Raw Shell Lock (`Ctrl+L`)**: Locks the prompt in Shell Mode with Tab filename completion.
* **Privileged Execution (`sudo`)**:
  * Execute administrative commands using `!sudo <command>` (or `sudo <command>` in locked shell mode).
  * **Zero-Flicker Cached Execution**: Automatically probes `sudo -n true` first. If credentials/timestamps are already cached, the command runs instantly without interrupting the UI.
  * **Two-Phase Interactive Authentication**: If password entry is required, CyGuide briefly suspends the TUI solely for `sudo -v` in the host terminal to prompt for your password. Once validated, the workbench resumes immediately.
  * **Foreground Live Output Streaming**: The actual command runs with piped standard I/O, streaming its live output line-by-line into the active terminal tab with CTF flag auto-detection, disk log spooling, and persistent session replay.

### Scope and execution

Review the target and all arguments before running a tool. Interactive `PowerWorkspaceFacade` defaults to `GatePolicy.UNRESTRICTED`, while Ether still enforces registered tool adapters and explicit policies when configured. These checks cannot establish permission to test a target or contain arbitrary shell commands. Explicit personal shell input runs with your account's privileges. Keep practice exercises in an authorized lab.

---

## 3. Learning Mode for guided practice

Choose **Learn** on Home. From the Practice dashboard, press **Esc** first.

The Learn dashboard lists tools by category on the left. Select one to see a short summary, availability and numbered recipes on the right. Choose **Open tool** to enter Learning Mode. In a lesson, use **Ctrl+Left** and **Ctrl+Right** to switch between Recipes, Output and Theory.

At 80 columns, the lesson opens with configuration visible and Tutor tucked away. Press **Ctrl+Alt+B** to show Tutor or **Ctrl+B** to show configuration. **Ctrl+I** opens the Tutor prompt and **Ctrl+N** opens Notes. Widen the terminal to restore your preferred pane widths. Panes you explicitly closed stay closed.

<p align="center">
  <img src="../../assets/learning_mode.png" alt="CyGuide Guided Learning Mode" width="100%">
</p>

### 1. Tool Browser
Use a terminal at least 80 columns wide and 24 rows high. If you shrink the terminal, resize it to continue or press **Esc** to go back.

* Type to search by tool name, category, summary, recipe or flag. Press **Down** to move from search to the results. **Ctrl+U** clears the filter.
* Use **Up** and **Down** to select a tool. **Ctrl+Up** and **Ctrl+Down** jump between categories in the filtered list.
* Press **Tab** to inspect the overview and available recipes. Use **Shift+Tab** to move back.
* Press **Enter** or **Right** in the list to open the selected tool without running a command. **Esc** returns from the lesson to the same search and selection. Leave the catalogue with **Esc** to start a fresh search next time.
* With the Recipes list focused, press **M** to mark the highlighted recipe complete or undo the mark. A **✓** appears beside completed recipes in Learn and Learning Mode. When you finish every recipe, the Learn sidebar shows a green **✓** beside the tool. CyGuide saves marks by tool and recipe name in `recipe-progress.json` in your data directory. Marking a recipe never runs it.
* For read-only guidance, try searching for **Domain Registrar**, open **whois**, then use **↑/↓** and **Enter** in the Recipes sidebar to jump to a card. Reading a card leaves the command preview unchanged.
* When a course source is available, open **Courses** with **C** from Home. Search by course or provider. Use **↑/↓** to preview a syllabus and **Enter** to start or resume. To choose a specific lesson, press **Tab** from the course list, move with **↑/↓** and press **Enter**.
* In the reader, **←/→** changes lessons, **↑/↓** scrolls and **End** jumps to the bottom. Press **M** to mark the current lesson complete or undo the mark. Moving between lessons never marks them complete. CyGuide saves your last lesson and completion marks in `course-progress.json` in your data directory. Reopen a course to resume that lesson.
* A green **✓** beside a course means you marked every lesson complete. Undo a lesson or recipe with **M** to remove the corresponding sidebar checkmark. In-memory runs keep progress only until exit.
* **Esc** returns from the reader to Courses. Press **Esc** again to return to the screen you opened Courses from. The bundled backup and recovery exercises work offline without running any tools.
* With a [course source](../developer/ARCHITECTURE.md#local-courses) that offers more material, press **C** to change courses or **P** to change providers.

<p align="center">
  <img src="../../assets/learning_mode_tools.png" alt="CyGuide Learning Mode Tool Selection" width="100%">
</p>

### 2. Interactive Lesson Screen

Press **Ctrl+I** to write a Tutor question. **F6** gives Tutor the full workspace and restores the lesson when pressed again. Your draft stays in place. The label below your draft shows the configured model and provider.

Use **Ctrl+J** for a new line and **Enter** to send. Type **/** to see commands, use **↑/↓** to choose one and press **Tab** to complete it. Try **/help** without a model. Use **/copy**, **/clear**, or **Ctrl+C** on selected text to copy or clear the conversation. **Esc** dismisses the command menu or expanded view before returning to the catalogue.

If a tool has no recipes, press **Ctrl+Left** from Recipes to read Theory. You can read and take notes offline. **No model** means Tutor has no model configured. **AI ON** enables questions and automatic explanations when a model is available.

* **Recipes** lists the current tool’s guidance. Bundled cards are read-only. Only workflow presets supplied by a tool can fill the command editor.
* **Target & Flag Editor (`FlagEditor`)**: Interactively customize flags, wordlists, and target parameters with live macro substitution (`{target}`, `{url}`, `{domain}`, `{wordlist:...}`).
* **Pre-flight Dependency & Parameter Verification (`PreflightVerifier` / `PreflightModal`)**:
  * Prior to spawning processes, CyGuide validates prerequisite binary presence on system `$PATH`, verifies wordlist files and macro expansions, resolves target variables, and enforces safety bounds (blocking prohibited privilege escalation like `sudo` in Learning Mode and link-local cloud metadata SSRF targets).
  * If missing dependencies or configuration errors are identified, the **Pre-flight Verification Modal** launches automatically with remediation actions (e.g., copying the exact install command or stripping invalid parameters) before execution proceeds.
* **Execution & Streaming**: Enter a target IP, domain, or URL and click `▶ RUN` to execute with real-time terminal output streaming (`TerminalStreamPane`), or `■ STOP` to terminate early. (Programmatic target sweeps across stored `GraphStore` nodes are also supported at the `LearningSession` coordination layer.)
* **AI Explainer Breakdown**: After execution, the AI tutor synthesizes:
  * Quick Target Summary
  * Discovered Services & Structured Findings Table (auto-correlated from `GraphStore`)
  * Detailed Command Flags Breakdown & Scanner Behavior
  * Key Security Takeaways & Hardening Advice
  * Recommended Next Commands
* **AI Tutor Chat**: Use the interactive chat prompt at the bottom right (`Ctrl+I` to focus) to ask specific questions about output lines, protocols, or commands. Supports slash commands:
  * `/help` (or `/?`): List all available tutor commands.
  * `/model` (or `/show`): Inspect currently active LLM backend profile and tool context.
  * `/recipes`: View workflow presets supplied by the active tool. Bundled reading cards appear in the Recipes tab.
  * `/summary` (or `/findings`): Request an on-demand educational summary of the current session.
  * `/flags`: Break down the currently active command flags.
  * `/ai [on|off]`: Toggle automated AI briefings on scan completion.
  * `/save` / `/load`: Save or load a `.cyglab` checkpoint.
  * `/copy`: Copy explanation text to the clipboard.
  * `/clear`: Clear the explanation pane.
  * `/bye` (or `/exit`, `/quit`): Return to Home.

### 3. Universal Multi-Tool Lab Sessions & Checkpoints (`.cyglab`)
Learning Mode operates as a unified investigation across multiple security tools, rather than isolating each tool into separate silos:
* **Tool Switching & Config Caching**: When switching tools (e.g., from `nmap` port discovery to `gobuster` web enumeration or `nikto`), CyGuide automatically caches your custom flags, target, and recipe index in `session.tool_configs`. Returning to a previously configured tool instantly restores your parameters.
* **Unified Graph & Notes**:
  * **Entity Knowledge Graph (`Ctrl+G` / `GRAPH`)**: Discovered security findings across all tools (hosts, open ports, endpoints, vulnerabilities) accumulate into a single shared graph. Toggle between Curriculum Recipes and the live Entity Browser at any time.
  * **Lab Notes & Markdown Export**: Student notes in the right Copilot `Notes` tab (`Ctrl+N` to focus) persist across all tool switches. Press `Ctrl+Alt+E` or click **`EXPORT`** (`⤓` in compact width) in the Notes toolbar to export notes into a standalone Markdown report (`exports/notes_*.md`).
* **Lab Checkpoints (`Ctrl+S` / `Ctrl+O`)**:
  * **Save Lab Checkpoint (`Ctrl+S` / `SAVE`)**: Serializes terminal stdout, all multi-tool graph entities, AI tutor dialogue, student notes, and per-tool configurations into a private `0o600` SQLite `.cyglab` archive (defaults to `lab_{target}_{timestamp}.cyglab`). Badged with `◆ LAB SESSION` or `◆ MULTI-TOOL (N TOOLS)`.
  * **Load a checkpoint** with `Ctrl+O` or `LOAD`. Use ↑ and ↓ to preview the selected save, then press Enter to restore it.
  * **Rename a checkpoint** with `F2`. Edit the name in the selected row and press Enter to save or Esc to cancel. CyGuide keeps the `.cyglab` extension.
  * **Delete a checkpoint** with `Delete`. Check the name in the list and press `Y` to permanently remove the saved file or Esc to cancel. Your current lesson and unsaved notes stay open.
  * **Reset Lab Session (`Ctrl+Alt+R` / `RESET`)**: Resets all terminal output, entity graphs, AI discussions, and notes back to pristine lab state after a confirmation dialog.

---

## 4. Configuration & The Command Palette (`Ctrl+P`)

Press `Ctrl+P` from anywhere in CyGuide to open the Command Palette.

<p align="center">
  <img src="../../assets/command_palette.png" alt="CyGuide Command Palette" width="100%">
</p>

### Configuration Modal (`S` on Home or `Ctrl+P` → `Config`)
Press **S** on Home or open the Command Palette (`Ctrl+P`) and select **Config** to access the multi-tab settings panel (`F2`–`F5` or `PageUp`/`PageDown` to switch tabs) for local models, cloud API providers, databases, and plugins. Personal preferences (AI settings, sidebar widths, `home_opened`, `home_recipes`, `home_sidebar_width`, and `home_sidebar_hidden`) are persisted to `~/.cyguide/settings.json` (or under `--data-dir`):

Use **Tab** to reach the footer and **Left** or **Right** to move between actions. **Save & Apply** takes you to the first invalid field and keeps your edits in place. Correct the highlighted fields and save again.

#### 1. Local LLM (Ollama)
Enable/disable local inference, set model names (e.g., `llama3`, `gemma`), configure custom endpoints, and run live connection checks:

<p align="center">
  <img src="../../assets/config_ollama.png" alt="CyGuide Local LLM Configuration" width="100%">
</p>

#### 2. Cloud AI & Multi-Key Profiles
Configure API keys for OpenAI, Anthropic Claude, Groq, OpenRouter, DeepSeek, and Gemini. Set fallback chains to prevent scan interruptions during rate limits:

<p align="center">
  <img src="../../assets/config_api.png" alt="CyGuide Cloud AI Profiles Configuration" width="100%">
</p>

#### 3. Database Settings
Bind to custom database paths (`--db`) or verify the centralized SQLite store:

<p align="center">
  <img src="../../assets/config_db.png" alt="CyGuide Database Settings" width="100%">
</p>

#### 4. Custom Tools & Plugins
Use `--tools` only with trusted adapter directories. An adapter is executable code. See the [contributor guide](../developer/CONTRIBUTING.md) for Ether ownership.

<p align="center">
  <img src="../../assets/config_tools.png" alt="CyGuide Custom Tools Configuration" width="100%">
</p>

### Live Tool Health Modal
Select **Tool Health** in the Command Palette to inspect binary and module availability on `PATH` across all registered Ether tools (`nmap`, `gobuster`, `nikto`, `subfinder`, `whois`, `dnspython`, `searchsploit`, `ffuf`, `nuclei`, `sqlmap`, `netexec`, and additional Ether adapters) with exact filesystem paths and package manager installation hints.

<p align="center">
  <img src="../../assets/tool_health.png" alt="CyGuide Tool Health Diagnostics Modal" width="100%">
</p>

---

## 5. Session Portability & Reporting

CyGuide provides native capabilities for exporting, archiving, and sharing investigations:

### 1. Machine-Readable Database Exports (`cyg session export`)
Export an atomic, self-contained SQLite archive of an investigation session:
```bash
cyg session export <session_id_or_name> exports/my_session.db
```

Import a session archive into a compatible installation (accepts a workspace UUID or workspace name):
```bash
cyg session import exports/my_session.db [-w <workspace_id_or_name>]
```

> [!NOTE]
> Treat archives as sensitive. Exported session data can contain targets and command metadata. Review stored records before sharing and import only trusted files. An archive cannot prove a complete execution history.

### 2. Executive & Technical Markdown Reports
Generate formatted Markdown reports summarizing discoveries, open ports, and attack paths:
```bash
cyg session export <session_id_or_name> exports/my_session.db -r reports/my_session_report.md
```
*(In Power Mode, you can also press `Ctrl+E` to trigger automatic export and reporting).*

---

## 6. CLI Commands & Diagnostics

CyGuide includes a full domain-driven CLI suite for non-interactive automation, diagnostics, CI/CD pipelines, and offline lab operations:

<p align="center">
  <img src="../../assets/cli.png" alt="CyGuide CLI Interface & Subcommands" width="100%">
</p>

### Global Options & Version
```bash
# Launch interactive dual-mode TUI workbench
cyg

# Print installed CyGuide version
cyg --version
cyg -V

# Display command-line usage and subcommands
cyg --help

# Startup flags for custom paths and AI modes
cyg --data-dir /path/to/data
cyg --db /path/to/my_database.db
cyg --ollama --model mistral
cyg --tools /path/to/custom_tools
cyg --offline   # Disable all LLM calls
```

### Diagnostic Doctor (`cyg doctor`)
Audit your Python runtime, system logs, database integrity, installed security tools, and optional AI backends:
```bash
# Human-readable formatted terminal table
cyg doctor

# Machine-readable JSON output for CI/CD pipelines
cyg doctor --json
```

### Diagnostic & System Logs (`cyg logs`)
Inspect application runtime logs, filter crash and panic tracebacks with flight recorder breadcrumbs, or clear logs:
```bash
# View the last 50 lines of the centralized system log (~/.cyguide/logs/cyguide.log)
cyg logs

# View the last 100 lines
cyg logs -n 100

# Filter for recent fatal crashes, unhandled exceptions, and UI panics
cyg logs --crashes

# Truncate and clear the system log
cyg logs --clear
```

### Session Lifecycle & Graph Portability (`cyg session`)
Inspect, export, import, or prune investigation sessions:
```bash
# List all sessions with finding counts & workspaces
cyg session list
cyg session list --workspace-id <ws_id> --json

# Export finding graph to portable SQLite .db
cyg session export "Default Session" exports/my_session.db

# Export findings to portable SQLite .db and compile Markdown report
cyg session export "Default Session" exports/my_session.db -r reports/investigation.md

# Import portable session .db into a workspace
cyg session import exports/my_session.db -w "Engagement-A"

# Delete a session and purge its entity graph
cyg session delete "Old Session" --force
```

### Workspace Container Management (`cyg workspace`)
Create, list, and delete engagement workspaces:
```bash
# List all workspaces with session counts
cyg workspace list

# Create a new engagement workspace
cyg workspace create "Acme Corp Pentest"

# Delete workspace and all its contained sessions
cyg workspace delete "Acme Corp Pentest" --force
```

### Security Tool Ecosystem Inspection (`cyg tool`)
Discover installed security tools, check PATH availability, and review tool-supplied workflow presets:
```bash
# List discovered tools, versions, and install status
cyg tool list

# Verify PATH availability across all tools (exits with 127 if missing)
cyg tool check

# Check if a specific binary is installed
cyg tool check nmap

# Display tool schema capabilities and workflow presets
cyg tool info nmap
```

### Lab Sandboxes & Checkpoints (`cyg lab`)
Manage universal multi-tool learning sessions and offline CTF mock targets:
```bash
# List saved .cyglab checkpoints
cyg lab list

# Save learning sandbox state to a checkpoint
cyg lab save lesson1 --target 127.0.0.1

# Restore learning sandbox from checkpoint
cyg lab load lesson1.cyglab

# Reset sandbox findings, timeline, and terminal buffers
cyg lab reset --force

# Start embedded offline mock target web server on loopback
cyg lab start --port 8888
```

### Performance measurements

The [benchmark report](../benchmarks/README.md) explains how to reproduce the synthetic client and Ether measurements from a checkout. These results depend on hardware and system load.

---

## 7. Master Keyboard Shortcuts Reference

<p align="center">
  <img src="../../assets/hotkeys.png" alt="CyGuide Keyboard Shortcuts Reference" width="100%">
</p>

### Global Shortcuts
| Shortcut | Action |
| :--- | :--- |
| `F1` | Open Keyboard Shortcuts Help Dialog (per-screen) |
| `Ctrl+P` | Open Command Palette (Commands, Config, Tool Health, Hotkeys) |
| `Ctrl+/` | Dismiss active notification toast (one at a time) |
| `Ctrl+Q` | Quit CyGuide, including while searching in Learn |

### Command Palette & Configuration Modal (`Ctrl+P`)
| Shortcut | Action |
| :--- | :--- |
| `Ctrl+P` | Open the Command Palette modal from any screen |
| `Type text` | Fuzzy real-time command search |
| `Up` / `Down` | Navigate matching commands |
| `Enter` or `Right` (`→`) | Execute highlighted command or open Config |
| `Left` (`←`) | Return to parent command list or dismiss modal |
| `PageUp` / `PageDown` | Switch tabs in Configuration dialog (`Ollama` ↔ `Cloud AI` ↔ `Database` ↔ `Tools`) |
| `F2` / `F3` / `F4` / `F5` | Jump directly to Configuration tab (`Ollama` / `Cloud AI` / `Database` / `Tools`) |
| `Escape` | Dismiss Command Palette or Configuration modal (`q` also closes Config) |

### Dashboard Shortcuts
| Shortcut | Action |
| :--- | :--- |
| `Ctrl+N` | Create a new Workspace |
| `Ctrl+S` | Create a new Session in active Workspace |
| `Ctrl+H` / `h` | Toggle Session History (Active vs. Archived) |
| `Ctrl+A` / `c` | Toggle Archive / Reopen for highlighted Workspace or Session |
| `F2` | Rename highlighted Workspace or Session inline |
| `Ctrl+B` | Toggle left Workspace navigation sidebar |
| `Ctrl+D` | Toggle Delete Mode / Confirm deletion |
| `Ctrl+M` | Toggle Organize (Move) Mode / Confirm Move |
| `Space` | Toggle item selection in Delete and Organize modes |
| `Escape` | Cancel Delete or Organize mode, otherwise return to Home |
| `Enter` | Launch Power Mode for highlighted Session |
| `Up` / `Down` | Navigate list items |

### Learning Mode Dashboard (Tool Catalog)
| Shortcut | Action |
| :--- | :--- |
| `Up` / `Down` | Select a tool |
| `Ctrl+Up` / `Ctrl+Down` | Jump to the previous or next category in the list |
| `Ctrl+U` | Clear the catalogue search |
| `Tab` in the course list | Browse lessons in the syllabus |
| `M` in Learning Mode | Mark the highlighted recipe or lesson complete, or undo completion |
| `Tab` / `Shift+Tab` | Move between search, results, details and actions |
| `Right` (`→`) or `Enter` | Launch highlighted tool directly into Learning Mode |
| `Type directly` | Instant type-to-search (automatically routes to search bar) |
| `Escape` | Return to Home (preserves active tool highlight) |
| `F1` | Open Keyboard Shortcuts Help Dialog |
| `Ctrl+Q` | Quit CyGuide |

### Learning Mode (Guided Lesson Screen)
| Shortcut | Action |
| :--- | :--- |
| `M` in the Recipes list | Mark the highlighted recipe complete or undo the mark |
| `Ctrl+Left` / `Ctrl+Right` | Cycle center workbench tabs (`Recipes` ↔ `Output` ↔ `Theory`) |
| `Ctrl+I` | Open Tutor and focus the prompt |
| `Ctrl+J` | Insert a new line in the Tutor prompt |
| `Ctrl+N` | Open Notes and focus the editor |
| `F6` | Expand Tutor and Notes full-screen, or restore the lesson |
| `Ctrl+Alt+E` | Export Student Notes to Markdown (`exports/notes_*.md`) |
| `Ctrl+S` / `SAVE` | Save universal lab checkpoint (`.cyglab` SQLite archive) |
| `Ctrl+O` / `LOAD` | Load saved laboratory checkpoint |
| `Ctrl+Alt+R` / `↻` | Reset laboratory session (confirmation dialog) |
| `Ctrl+G` | Toggle between Curriculum Recipes and Discovered Entity Knowledge Graph |
| `Ctrl+B` | Toggle left lesson configuration sidebar |
| `Ctrl+Alt+B` | Toggle right AI Copilot pane |
| `Ctrl+[` / `Ctrl+]` (or `Alt+[` / `Alt+]`) | Shrink / expand left sidebar width |
| `Ctrl+Alt+[` / `Ctrl+Alt+]` | Expand / shrink right AI Copilot width |
| `Enter` in Recipes | Jump to a bundled reading or select a workflow preset |
| `▶ RUN` | Execute configured tool command |
| `■ STOP` | Stop currently running tool scan |
| `ASK AI` | Ask AI Tutor to explain active command or workflow recipe |
| `AI ON / AI OFF` | Enable or pause Tutor questions and automatic explanations |
| `COPY` / `Ctrl+Y` | Copy explanations to clipboard (`Ctrl+C` copies mouse selection) |
| `/summary`, `/flags`, `/recipes`, `/help` | AI Tutor slash commands in bottom dock |
| `Escape` | Return to Tool Browser (preserves active tool highlight) |
| `F1` | Open Keyboard Shortcuts Help Dialog |

### Power Mode Shortcuts
| Shortcut | Action |
| :--- | :--- |
| `Ctrl+T` | Open a new terminal tab |
| `Ctrl+W` | Close active terminal tab (safely terminates running process) |
| `Ctrl+Y` | Copy active terminal tab log to clipboard |
| `Ctrl+K` | Kill / terminate running process in active tab (`SIGTERM`) |
| `Ctrl+R` | Reopen an archived session (restores write mode) |
| `Ctrl+PageUp` / `Ctrl+PageDown` | Switch to previous / next workbench tab |
| `Shift+Enter` / `Alt+Enter` / `Ctrl+J` | Execute command in a new terminal tab |
| `Ctrl+Tab` / `Ctrl+Right` | Switch to next Session in current workspace |
| `Ctrl+Shift+Tab` / `Ctrl+Left` | Switch to previous Session in current workspace |
| `Ctrl+B` | Toggle sidebar (Entity Browser, Job Queue, Suggestions) |
| `Ctrl+[` / `Ctrl+]` (or `Alt+[` / `Alt+]`) | Shrink / expand left sidebar width |
| `Ctrl+Alt+[` / `Ctrl+Alt+]` | Expand / shrink right scratchpad width |
| `Ctrl+N` | Toggle persistent Markdown Scratchpad |
| `Ctrl+G` | Toggle Global Entity Graph (Session-scoped vs Workspace-wide) |
| `Ctrl+E` | Export session findings (SQLite DB archive & Markdown report) |
| `F3` | Open or close session context from the prompt |
| `Ctrl+L` | Toggle Raw Shell Lock mode |
| `F2` | Edit the session title from the prompt or the highlighted entity alias in the tree. Enter saves and Esc cancels. |
| `Escape` | Exit Power Mode and return to Dashboard |

### Command Prompt & Interaction Shortcuts
| Context | Shortcut | Action |
| :--- | :--- | :--- |
| **Prompt** | `!` prefix | One-time raw shell execution (bypasses tool adapter) |
| **Prompt** | `> !` or `! !` | Quick toggle between Tool (`>`) and Shell (`!`) mode |
| **Prompt** | `Tab` | CWD filename auto-completion (in Shell-Locked mode) |
| **Prompt** | `Up` / `Down` | Navigate command execution history |
| **Entity Tree** | Click / Highlight | Select entity node to bind `$TARGET`, `$PORT`, `$SERVICE` |
| **Job Queue** | Click / Select | Switch to job's terminal tab (auto-swaps active session) |
