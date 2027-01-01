# CyGuide glossary

These terms describe the [accepted design](docs/developer/planning-decisions.md). See the [roadmap](docs/developer/ROADMAP.md) for delivery status.

## Learning

- **Home** — Personal landing screen for opening Learn or Practice and resuming recent work without replaying actions.
- **Learn** — Dashboard for finding a tool, previewing recipes and opening Learning Mode or Courses.
- **Practice** — Dashboard for organizing personal workspaces and opening sessions in Power Mode.
- **Provider** — A named group of courses in the [local course model](docs/developer/ARCHITECTURE.md#local-courses).
- **Course** — An ordered sequence of lessons. Course data determines the order independently of the tool registry.
- **Lesson** — A title and plain-text reading with optional tool references. Reading a lesson never runs a tool.

## Personal practice and Ether

- **Workspace** — A local grouping of sessions. A workspace can organize one practice lab.
- **Session** — A local timeline of actions and findings. A session archive can transfer stored records. It cannot reconstruct every terminal interaction.
- **Lab checkpoint** — A personal `.cyglab` file for restoring Learning Mode state.
- **Registered tool** — An Ether integration with a manifest and adapter. Registration, installation, permission to run and availability of a lesson are separate checks.
- **Workflow recipe** — Optional tool metadata that helps a learner prepare arguments. A recipe is independent of lesson order.
- **Read-only recipe** — A [tool-specific study card](docs/developer/ARCHITECTURE.md#tool-recipes) in Learn. Selecting it displays guidance and leaves the command unchanged.
- **Action** — A request to perform work. Ether's gateway applies execution policy. An ExecutionSession manages running work and output.
- **Finding** — A structured observation in an [Ether schema](docs/developer/SCHEMA_REGISTRY.md). The schema's primary identity key (PIK) fields identify the observation for merging. Findings are optional.
- **Entity graph** — Related findings stored as nodes and edges by Ether's GraphStore. The graph describes observations, while the timeline records activity.
