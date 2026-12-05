## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.

## obsidian

- The graph is mirrored as an Obsidian vault at `graphify-out/obsidian/` (open that folder in Obsidian as a vault).
- After `graphify update .`, run `graphify export obsidian` to refresh the vault.
- Never write secrets, card data, tokens or credentials into graph/vault notes (PCI-DSS).

## langchain docs

- Stack: LangChain Deep Agents + LangGraph. Never answer LangChain/LangGraph/Deep Agents API questions from memory.
- Use the `docs-langchain` MCP (guides, how-tos) and `reference-langchain` MCP (API reference) before writing or changing LangChain code.

## architecture

- Modular monolith; read `docs/ARCHITECTURE.md` before adding code. One folder per domain in `src/hr_agent/modules/<domain>/` with `models.py`, `schemas.py`, `service.py`, `router.py`, `tools.py`.
- Routers stay thin (schema in, one service call, `response_model` out). Business rules and `rbac.authorize` live in services; services raise `DomainError` subclasses from `core/errors.py`, never HTTP errors.
- Never import a module that has side effects just to "smoke test" it. `python -m hr_agent.seed --yes` drops every table on `DATABASE_URL`; do not run it without being asked.
- Payroll: the assistant may read, preview and check only. Never add a tool that prepares, approves, releases or pays a run, or that changes a rating, salary or employment status; those are people's decisions (see `docs/ARCHITECTURE.md`).
- Proactive checks (`modules/monitoring`, `insights`, `feedback`): detectors only read and return findings; `service.run_monitor` is the single writer. Anomaly, compliance and feedback output is a flag for a person, never a decision, and the assistant has no tool that acknowledges, resolves, messages or submits. Statutory limits in `monitoring/rules.py` are fictional until legal replaces them. Feedback must stay anonymous: never add an employee id (or anything that identifies the sender) to `hr.feedback`, and never add a tool to submit it.
- Run `ruff check src tests migrations` before finishing; it must pass.

## frontend

- `frontend/` is React + TypeScript (Vite). Keep the access token in `sessionStorage` only, load no third-party scripts, never render raw HTML from the assistant. Never put secrets, card data or real employee data in the frontend code, tests or fixtures. Run `npm run typecheck && npm test` in `frontend/` before finishing.

- UI standards (new and changed screens; a full redesign of existing pages is planned after S5):
  - Look: calm enterprise HRIS, not generic AI SaaS (no gradients, glows or emoji). Colours come only from the CSS variables in `styles.css`; the accent (`--accent`) is for primary actions and the active menu item. System fonts, no web fonts; `font-variant-numeric: tabular-nums` on amounts (BDT), dates, counts and hashes.
  - Spacing on a 4px scale (4, 8, 12, 16, 24, 32); controls 36 to 40px high; clear type scale (page title, section heading, label, body, muted helper).
  - Status values render as pill badges with text (never colour alone, WCAG AA in light and dark).
  - Dense pages: tabs, and create or edit forms behind a header action (drawer or dialog) instead of stacking many forms; filters in one row above the table.
  - Tables: inside a `.table-wrap` (`overflow-x: auto`), never `display: block` on the table; numbers right-aligned; clear empty states and skeletons instead of bare "Loading…".
  - Reuse shared primitives (PageHeader, StatusBadge, Tabs, Drawer, DataTable, StatCard, EmptyState) once they exist instead of repeating markup.
  - Accessibility: landmarks, one h1 then h2/h3 in order, labelled inputs, `aria-expanded`/`aria-pressed`/`role="status"`/`role="alert"` where they apply, full keyboard use (Escape closes drawers and dialogs), visible `:focus-visible`, targets of 40px, motion off under `prefers-reduced-motion`.
  - Keep API contracts, permissions and exported test helpers intact when restyling; no UI framework or new npm package without asking.
