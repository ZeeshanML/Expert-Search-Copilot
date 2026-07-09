---
name: codebase-to-okf
description: >-
  Hand-author an Open Knowledge Format (OKF v0.1) knowledge bundle by reading
  a project's SOURCE CODE (not pre-existing markdown docs) — routers/handlers,
  models, services, config, data files — and writing new concept documents
  that describe it. Use this whenever the user wants to turn a codebase,
  service, API, or app into an OKF bundle, document a project as OKF, or
  prepare an OKF bundle for a demo/talk when there's little or no existing
  documentation to convert. Also use this to update an existing OKF bundle
  when the code it describes has changed (see Stage 5) — orient via the
  bundle's own index.md/frontmatter first, then edit in place rather than
  rebuilding from scratch. This is judgment work, not mechanical
  reformatting — extracting concepts from code requires actually
  understanding what the code does.
---

# codebase-to-okf

There is no tool that reads arbitrary source code and reliably writes accurate
documentation from it — this is why this skill is mostly a methodology and a
checklist, not a script. (Google's own `reference_agent` enrichment tool only
reads BigQuery table/dataset metadata; it has no concept of reading
application source.) The mechanical tail end — conformance checking and
visualization — is `scripts/okf_tool.py`, since the bundle format is the same
regardless of how the content was produced:

```bash
python3 .claude/skills/codebase-to-okf/scripts/okf_tool.py check --bundle <bundle-folder>
python3 .claude/skills/codebase-to-okf/scripts/okf_tool.py visualize --bundle <bundle-folder> --name "<Project Name>"
```

Always pass `--name` with the actual project's name — the bundle directory
is almost always named something generic like `okf-bundle`, and that's what
the graph's header title falls back to if you don't (same default Google's
own `reference_agent visualize` uses, for the same reason).

## Workflow

Run this end to end in one pass, without pausing for approval between
stages — read, design the concept list, and build the whole bundle in one
go. The stages below are a checklist for how to think about it, not
checkpoints to stop at.

### Stage 1 — Read before you write

Read, in this order: any README, existing docs, config files / `.env.example`
/ deployment scripts, then the source itself — entry points first (routes,
handlers, `main`), then models/schemas, then services/business logic. Don't
start drafting concepts until you have a mental model of the whole thing;
half-understood code produces confidently-wrong documentation.

### Stage 2 — Design the concept list

Decide the concept list with a one-line rationale each before creating files,
and mention the list in your final summary so the user can see the shape of
what got built — but don't block on approval before writing. A concept is
**one atomic thing** — don't combine unrelated pieces into one file just
because they live in the same source file. A backend service typically
decomposes into concepts like:

- **API Endpoint** — one per route/handler with a distinct request/response contract.
- **Dataset** — the data assets the system reads or produces.
- **Model** / **System Component** — the models, storage systems, and external
  services the app depends on (an embedding model, an LLM, a database, a
  vector store — each is its own concept if more than one process depends on
  it, since that's exactly what cross-linking should surface).
- **Process** — a multi-step flow that ties components together (an ingestion
  pipeline, a request-handling pipeline, a background job) — this is often
  where the most valuable "how it actually works" content lives, and it's
  easy to under-scope by folding this into the API endpoint doc instead of
  giving it its own concept.
- **Configuration** — a single cross-cutting concept for env vars / settings,
  linked from everything that reads a setting, rather than repeating config
  details inline in every concept that uses one.

Design for a real cross-linking graph, not a flat list: if concept A's
behavior only makes sense in terms of concept B, link them and say so in
prose. A bundle with zero meaningful cross-links doesn't demonstrate anything
progressive disclosure is for.

### Stage 3 — Build

Frontmatter minimums: `type` (required), `title`, `description`. Add `tags`
and `timestamp` only where genuinely useful — don't fill fields to fill them.
For `timestamp`, prefer a real signal (last commit date touching that area)
over today's date, which is accurate for the bundle's creation but not for
"when did this fact become true."

Use bundle-relative **absolute** links (`/path/to/concept.md`) — this is the
spec's recommended form (§5.1) because it's stable when files move within
their directory. See **Known pitfalls** below before assuming every consumer
actually resolves these correctly.

`index.md` (one per directory, including root) and `log.md` are reserved —
never author them as concepts. `index.md` carries no frontmatter except an
optional root-level `okf_version`; `log.md` carries none at all and uses
`## YYYY-MM-DD` date headings, newest-first.

In each `index.md` entry, show the concept's `type` alongside its title and
description, e.g. `` - [Title](/path/to/concept.md) (Type) — description. ``.
This costs nothing now, but it's what makes Stage 5's update workflow able to
shortlist candidate concepts straight from `index.md` later, without opening
every file's frontmatter.

### Stage 4 — Self-check, then test with a fresh agent

Run the mechanical validator first — it's cheap and catches syntax-level
mistakes (missing `type`, frontmatter on a reserved file, broken links):

```bash
python3 .claude/skills/codebase-to-okf/scripts/okf_tool.py check --bundle <bundle-folder>
```

**But a clean structural check does not mean the bundle is factually
correct.** The validator can't tell you that a concept doc describes intended
behavior that the code doesn't actually implement. The only way to catch that
is to test the bundle the way a real consumer would:

1. Spawn a **fresh** agent/session with no memory of how the bundle was
   authored.
2. Give it **only the bundle folder** — explicitly forbid it from reading the
   original source. The whole point is checking whether the bundle is
   self-sufficient.
3. Ask it a spread of questions — at least one answerable from a single
   concept, one requiring 2-3 linked concepts, one requiring reasoning across
   3+ files (e.g. tracing a stateful process across a threshold/branch point).
   Require it to cite which file(s) supported each part of its answer.
4. Where its answer conflicts with what the bundle claims, that's a signal
   the *bundle* is wrong, not the agent — go re-verify against the actual
   source and fix the docs. Don't rationalize the disagreement away.

Optionally, also run the same questions against a fresh agent given only the
*original* source/docs (no bundle), to get honest before/after numbers. Don't
assume the bundle will win — for a small codebase and a capable coding agent,
reading raw source directly can be just as fast and just as accurate. The
bundle's real value is usually elsewhere: it's consumable by things that
aren't a code-reading agent (a graph viewer, a wiki tool, a less-capable
model), it survives a rewrite in a different language, and it lets someone
who doesn't read the implementation language verify an answer against a
named, typed concept instead of a line number.

### Stage 5 — Updating an existing bundle

When the bundle already exists and new information shows up (a code change,
a bug fix, a new feature), don't rebuild from scratch and don't just append a
new file or a new paragraph. Orient first, the same narrowing pattern a
*reader* of the bundle would use to answer a question, then make the
smallest correct edit — this mirrors Andrej Karpathy's "Ingest" operation for
LLM-navigable knowledge bases, made concrete for OKF's actual file structure.

1. **Orient via `index.md`.** Read the bundle root's `index.md` and the
   subdirectory `index.md` closest to the new information, to see what
   already exists. Cheap, small files — do this before anything else.
2. **Shortlist via type, without opening full files.** Compare the new
   information against each nearby concept's `type` and one-line description
   (visible directly in `index.md` if Stage 3's convention was followed) to
   build a shortlist of concepts that might already cover it.
3. **Open only the shortlisted candidates** and read their bodies to judge:
   is this genuinely the same atomic thing, or something related but
   distinct?
4. **Decide, deliberately:**
   - Same concept, same atomic thing → update that file's body in place.
   - Related but genuinely different → create a new concept file (Stage 2's
     atomicity rule still applies), and cross-link it to what it relates to.
   - New information contradicts what's already written → **don't silently
     overwrite.** Flag the contradiction in your summary and let the user
     resolve which claim is correct — the same "don't rationalize the
     disagreement away" discipline as Stage 4, just triggered by a
     human-reported change instead of a fresh-agent-reported one.
5. **Merge into structure, don't append to the bottom.** If a schema
   changed, edit the schema table row. If a fact is now stale, correct the
   line in place — don't leave the old and new claims both sitting in the
   file. A concept doc that contradicts itself is worse than one that's
   simply out of date.
6. **Update cross-links where it genuinely helps navigation, not as a
   blanket rule.** If concept A now meaningfully relates to concept B,
   consider whether B should link back to A too — but don't mechanically
   force a back-link for every reference; a passing mention doesn't always
   need the reverse spelled out, and forcing it produces noisy, low-signal
   "related" sections.
7. **Update `index.md` and `log.md`, but selectively:**
   - `index.md` only needs a change if a concept was added, removed, or its
     one-line description meaningfully shifted. Leave it alone for internal
     edits that don't change what the entry promises.
   - `log.md` gets a new dated entry (or a new bullet under today's existing
     date heading) every time, even for small changes — it's append-only
     history, and it's cheap to write.
8. **Lint after every update; only re-run the broad check periodically.**
   Run `okf_tool.py check` after every update — cheap, catches structural
   regressions immediately, no reason to ever skip it. But don't re-run the
   full Stage 4 fresh-agent test on every small edit; that's built for
   catching drift across the whole bundle, not for verifying one paragraph,
   and it isn't free (it spins up a subagent). Re-run it periodically, or
   before anything that matters (a demo, a release, a batch of several
   updates) — the same cadence logic as a full test suite versus a single
   unit test.

## Known pitfalls (found the hard way — check for these)

- **A docstring or comment describing intended behavior is not proof of
  actual behavior.** Trace the real call order before documenting a
  conditional as true — a guard meant to detect "this hasn't happened yet"
  can be dead code if something upstream already changed the state it's
  checking before the guard runs. This class of gap tends to survive the
  structural check and even a careful read of the code, and only surfaces
  once Stage 4's fresh-agent test asks a question that depends on it —
  which is exactly why Stage 4 isn't optional.
- **Don't trust a third-party OKF consumer/visualizer to correctly implement
  the spec, even a reference implementation.** Google's own `reference_agent`
  visualizer silently drops every cross-link written in the spec's own
  *recommended* form (`/`-prefixed absolute links) — its link-extraction
  regex explicitly skips anything starting with `/`, treating it like an
  external URL. It also doesn't exclude `log.md` from the concept graph,
  so it shows up as a spurious "Unknown"-typed node. Test your actual
  rendering/consumption path before a demo instead of assuming "spec-compliant
  in, spec-compliant out." That said, its actual viewer frontend (Cytoscape.js
  graph, draggable nodes, layout switcher, `marked.js`-rendered detail panel)
  is good and worth reusing — `okf_tool.py visualize` vendors that frontend
  (`scripts/viz_assets/`) with the two JS libraries it depends on inlined
  locally, and only replaces the buggy Python-side link-extraction step with
  this project's own (already correct) graph builder. Don't throw out a
  reference implementation's UI just because its backend has bugs — isolate
  which layer is actually broken before deciding what to rebuild.
- **`pip install`-ing Google's reference agent pulls in unrelated heavy
  dependencies** (`google-adk`, `google-cloud-bigquery`) even if you only
  want its `visualize` subcommand, because its CLI does unconditional
  top-level imports of the BigQuery-enrichment code path regardless of which
  subcommand you invoke. You don't need to install that package at all to get
  its viewer — `okf_tool.py visualize` only needed the three static
  `viewer/{templates,static}` files copied out of a throwaway clone, once.
- **A visualizer that "loads from a CDN" is not actually self-contained.**
  Google's version loads Cytoscape.js/marked.js from `cdn.jsdelivr.net` at
  view time despite its own README calling the output self-contained — it
  silently breaks with no internet at demo time. Download the two library
  files once and inline them into the HTML template's `<script>` tags instead
  of leaving `<script src="https://...">` in place; check the final output
  for zero `src="http`/`href="http` matches before trusting it's offline-safe.
- **Markdownlint's `MD025` (multiple H1s) will flag every OKF concept file**,
  because the spec's own convention is multiple top-level `#` section
  headings per document (`# Schema`, `# Examples`, `# Flow`, ...). That's
  expected — it's a generic linter default clashing with OKF's actual body
  convention, not a real problem. Don't "fix" it by demoting headings.
