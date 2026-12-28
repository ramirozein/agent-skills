# Create editable software diagrams

Identify the question and the audience first. For current behavior, trace the entry point, controls, calls, persistence, returns and failure paths from the actual project. For design, label the scope as proposed. When facts are missing, draw only the confirmed portion, identify omissions and ask for the fact that determines the next branch. Never infer a permission from an association or an order from a list of stakeholders.

## Produce the view

Write a UTF-8 JSON source per view, usually in `business-logic/diagrams/` or the project's existing documentation directory. Keep stable IDs across views. Use the [local renderer](../scripts/draw.py) with the actual skill path. It emits a standalone SVG beside the source.

```sh
python3 -I -S /path/to/software-engineering/scripts/draw.py path/to/view.json
```

Use `-o path/to/view.svg` for a different destination, or `--replace` to regenerate a reviewed output from its source. Keep the JSON with the SVG. The diagram command never runs project code. Rendered diagrams are descriptive. The executable verification path separately checks the modeled policy. When using the finite model, align class attributes, cardinalities and state transitions with its generated PlantUML files. Check both views after any rule change.

Every document has `type`, a short `title` and an optional `subtitle` describing scope, assumptions or the reading key. Use the reader's language for content. Keep labels short and printable (up to 240 characters). IDs start with an ASCII letter and use letters, digits, hyphens or underscores (up to 64 characters). The renderer rejects unexpected fields. Limit each source to 1 MiB.

For a localized view, use the optional top-level `display` object. Set `caption` to the translated notation name. In a RACI matrix also set `activity` and `legend` to the translated first column and key, preserving all six symbols. Supply localized start and end labels in flowcharts. Keep formal UML keywords unchanged.

## Choose the notation

| Question | Type | Required content |
| --- | --- | --- |
| Who communicates with whom, in what order? | `sequence` | Lifelines and messages over time |
| What activities, branches and parallel checks occur? | `activity` | Actions and guarded control flows |
| How does one object change over time? | `state` | States, triggers, guards and effects |
| How does a procedure reach an outcome? | `flowchart` | Operations, input/output, decisions and terminals |
| What types and associations exist? | `class` | Class members and typed relationships |
| What data is stored and how is it related? | `erd` | Entities, fields, keys and Crow's Foot cardinalities |
| Which units depend on others? | `component` | Software components and directed dependencies |
| Where does the software run? | `deployment` | Execution nodes, deployed artifacts and communication paths |
| Where do workloads run across clouds or sites? | `cloud` | Provider boundaries, nested scopes, resources and traffic or private links |
| Who uses the system and for what goals? | `use-case` | Roles outside the system boundary, use cases inside |
| What activities deliver value? | `value-chain` | Primary stages, support activities and recipient outcome |
| Who does, owns, advises on or receives the work? | `raci` | Confirmed assignments and explicit unknowns |
| How do alternatives differ? | `comparison` | Options assessed on the same criteria |

The renderer implements a focused subset of each notation. For a different requested notation or unsupported symbol, use the project's established editable format or author a standalone SVG directly with the same visual conventions. Preserve semantic distinctions and state what could not be verified. Never silently substitute a different notation.

## Sequence

Supply `participants` in horizontal order, each with `id`, `label` and optional `kind` (`actor` or default `participant`). Supply `events` in chronological order. Use 1–12 participants and up to 128 events.

- Send a message with `from`, `to`, `label` and optional `kind`. A synchronous call (`sync`, default) has a solid head. Use `async` for an independent signal and `return` for a dashed reply to a previous synchronous call. A self-call repeats the ID.
- Open a combined fragment with `{"fragment":"alt","guard":"condition"}`. Add an alternative with `{"else":"other condition"}`. Close with `{"end":true}`. A single conditional block uses `opt` and repetition uses `loop`, each with a guard and no else. Supply plain guards without brackets. Keep fragments balanced, nonempty and nested at most six deep.
- Attach a note with `{"note":"Explanation","over":["left","right"]}` using one or two known participant IDs. Keep explanatory text outside message labels.

## Grid-based views

Use `nodes` and `edges` arrays. Each node has an `id`, zero-based integer `row` and `col`, plus the view-specific keys below. Give each node a distinct cell. Each edge references `from` and `to` IDs, with an optional `label` unless stated otherwise. Choose a grid based on the main path and group close collaborators. The renderer measures labels and routes connectors.

### Process and lifecycle

Supply `kind` on every node. Use up to 80 nodes and 160 edges, with coordinates from 0 through 63. Name work with a verb and states with a stable condition. Use `label` on actions, processes, I/O and states. Use `start` and `end` with no label for UML initial and final symbols. Give a start one outgoing edge and a final no outgoing edges. Cycles need no artificial end. When an initial node is present, all nodes must be reachable.

- `activity` uses `action`, `decision`, `merge`, `fork` and `join`. Use one incoming edge and distinct guarded alternatives at a decision, and several alternative inputs into one outgoing path at a merge. Only parallel work uses fork and join bars. Reserve a separate row per bar, with parallel branches in different columns and flow downward through each bar.
- `state` uses `state` and `choice`. An initial transition may show an effect starting with `/`. Use `trigger [guard] / effect` on regular transitions as appropriate. Self-transitions are supported. A partial view may omit the initial marker. Do not invent one.
- `flowchart` uses `process` rectangles, `io` parallelograms, labeled `decision` diamonds and optionally labeled terminators. Allow retries to return to an earlier check. Label branches with answers to the decision question.
- Supply distinct edge labels for all decision and choice outcomes. UML guards are bracketed automatically. Check branch coverage and exclusivity against the actual policy. Shape validation cannot establish these facts.

### Structural views

Use up to 32 nodes, 48 edges and positions from 0 through 31. Include a `label` on every node. Unused grid rows and columns are compacted. Keep relationship labels short.

- `class` nodes optionally include `stereotype` without guillemets, `attributes` and `methods` as lists of UML member strings. Use visibility, types and signatures where known. Use edge `kind` of `association` (default), `directed`, `aggregation`, `composition`, `generalization`, `realization` or `dependency`. The diamond goes on the whole at `from`. Use composition only for exclusive ownership with dependent lifetime. Generalization points to the parent, realization to the contract, dependency to the supplier. Provide `fromMultiplicity` and `toMultiplicity` as strings only for association ends.
- `erd` nodes require `fields` with `name`, `type` and optional `key` of `PK`, `FK` or `PK/FK`. Both edge multiplicities are required, each one of `1`, `0..1`, `0..*`, `1..*`. Place the possible count at the end being counted. Check minimums, uniqueness and nullability in the actual schema. Ask about an unknown bound instead of inventing an optional relationship.
- `component` draws rectangles marked as components. Each dependency goes from dependent to supplier. Label the interface if known. Keep runtime message order in a separate sequence diagram.
- `deployment` accepts optional node `kind` of `node`, `device` or `executionEnvironment`, and optional `artifacts` as a list of deployed names. Connect nodes with solid communication paths. Omit sensitive hostnames and addresses.
- `use-case` also requires a top-level `system` name. Put nodes of kind `actor` in column zero and `case` in positive columns. Use verb phrases for goals. Edges accept only `from`, `to` and optional `kind`. Default associations connect actors with goals. `include` points from a base goal to required reusable behavior. `extend` points from optional behavior to the extended goal.

## Cloud views

Use `cloud` for AWS, Azure, Google Cloud and hybrid or multi-cloud architecture. Nest groups and resources instead of placing every item on one shared grid. Follow the [cloud guide](cloud.md) for provider boundaries, resource kinds and traffic or private links.

## Business views

Follow the [discovery guide](discovery.md) for semantics. These views use ordered lists instead of grid coordinates.

- `value-chain` requires `stages` in value-producing order (1–10 objects with `label` and optional `output`), and `outcome` describing the value received. Use optional `support` for up to eight cross-cutting activity labels.
- `raci` requires `roles` (1–20 objects with `id` and `label`) and `activities` (1–80 objects with `label` and `assignments`). Each assignments object maps role IDs to `R`, `A`, `C`, `I`, `AR`, `-` or `?`. Omitted cells remain unknown. An empty assignments object is a valid incomplete row.
- `comparison` requires `criteria` (1–12 distinct strings) and `items` (2–6 objects with `label` and `values`). Map every criterion to a text value. Only include an `axis` label when the ordering is supported by evidence. Omit it for unordered alternatives.

## Visual review

The shared style uses dark ink, a white background, teal emphasis, amber for decisions or unresolved details, and a consistent typographic scale. Preserve standard markers, line styles and shapes. Color is supplemental. Use plain labels, visible guards, explicit cardinalities and a clear title. Avoid decorative icons, gradients, dense prose and unnecessary frames.

Inspect the SVG at reading size. Check label wrapping, connector intersections, endpoint direction, branch meaning, alignment and source fidelity. Trace the common path and at least one exception where present. Shorten labels or move nodes if routing is crowded. Split large views by responsibility or scenario. Hand over both source and SVG and disclose any rendering or semantic checks that were not possible.
