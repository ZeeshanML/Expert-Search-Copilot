#!/usr/bin/env python3
"""
okf_tool.py -- mechanical support for the codebase-to-okf skill.

Two subcommands:
  check      Validate a bundle against the OKF v0.1 conformance rules.
  visualize  Render a bundle as a single self-contained interactive HTML graph.

Picking a good `type`, writing an accurate one-line `description`, and
extracting concepts from source code in the first place is judgment work --
that's what the codebase-to-okf skill's methodology is for (see SKILL.md).
This script only handles the mechanical, deterministic tail end: validating
the bundle's structure and rendering it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("okf_tool.py requires PyYAML. Install it with: pip install pyyaml")

RESERVED = {"index.md", "log.md"}
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".claude"}
FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)\)")


# --------------------------------------------------------------------------
# shared parsing helpers
# --------------------------------------------------------------------------

def split_frontmatter(text: str) -> tuple[dict, str]:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    try:
        fm = yaml.safe_load(m.group(1))
    except yaml.YAMLError:
        fm = None
    body = text[m.end():]
    return (fm if isinstance(fm, dict) else {}), body


def iter_markdown_files(root: Path):
    for path in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
            continue
        yield path


def concept_id(path: Path, root: Path) -> str:
    return path.relative_to(root).with_suffix("").as_posix()


# --------------------------------------------------------------------------
# check
# --------------------------------------------------------------------------

def cmd_check(args: argparse.Namespace) -> int:
    bundle = Path(args.bundle).resolve()
    if not bundle.is_dir():
        sys.exit(f"Bundle folder not found: {bundle}")

    errors: list[str] = []
    warnings: list[str] = []
    all_files = list(iter_markdown_files(bundle))

    for path in all_files:
        rel = path.relative_to(bundle)
        text = path.read_text(encoding="utf-8")
        fm, _ = split_frontmatter(text)
        has_fm_block = bool(FRONTMATTER_RE.match(text))

        if path.name == "index.md":
            if has_fm_block and rel != Path("index.md"):
                errors.append(f"{rel}: non-root index.md must not have frontmatter")
            elif has_fm_block and set(fm.keys()) - {"okf_version"}:
                errors.append(f"{rel}: root index.md frontmatter may only contain okf_version")
            continue

        if path.name == "log.md":
            if has_fm_block:
                errors.append(f"{rel}: log.md must not have frontmatter")
            dates = re.findall(r"^## (.+)$", text, re.MULTILINE)
            for d in dates:
                if not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
                    errors.append(f"{rel}: log heading '{d}' is not ISO 8601 YYYY-MM-DD")
            continue

        if not has_fm_block:
            errors.append(f"{rel}: missing frontmatter block")
            continue
        t = fm.get("type")
        if not t:
            errors.append(f"{rel}: missing non-empty 'type'")
        elif str(t).startswith("TODO"):
            warnings.append(f"{rel}: type is still a TODO placeholder")
        d = fm.get("description")
        if d and str(d).startswith("TODO"):
            warnings.append(f"{rel}: description is still a TODO placeholder")

    for path in all_files:
        rel = path.relative_to(bundle)
        text = path.read_text(encoding="utf-8")
        for m in LINK_RE.finditer(text):
            target = m.group(2)
            if "://" in target or target.startswith(("#", "mailto:")):
                continue
            if not target.endswith(".md"):
                continue
            if target.startswith("/"):
                resolved = bundle / target.lstrip("/")
            else:
                resolved = (path.parent / target)
            try:
                resolved = resolved.resolve()
                resolved.relative_to(bundle.resolve())
            except ValueError:
                warnings.append(f"{rel}: link '{target}' resolves outside the bundle")
                continue
            if not resolved.is_file():
                warnings.append(f"{rel}: broken link -> {target}")

    print(f"Checked {len(all_files)} file(s) in {bundle}")
    if errors:
        print(f"\n{len(errors)} CONFORMANCE ERROR(S) (bundle is not spec-conformant):")
        for e in errors:
            print(f"  - {e}")
    if warnings:
        print(f"\n{len(warnings)} warning(s) (spec-legal, but worth a look):")
        for w in warnings:
            print(f"  - {w}")
    if not errors and not warnings:
        print("Bundle is conformant with no warnings.")
    return 1 if errors else 0


# --------------------------------------------------------------------------
# visualize
# --------------------------------------------------------------------------

# Categorical palette, fixed order -- see the dataviz skill's references/palette.md.
_PALETTE = ["#2a78d6", "#1baf7a", "#eda100", "#008300", "#4a3aa7", "#e34948", "#e87ba4", "#eb6834"]
_OTHER_COLOR = "#898781"
_ASSETS = Path(__file__).parent / "viz_assets"


def _build_graph(bundle: Path):
    """Build a Cytoscape.js-shaped graph: nodes/edges as {"data": {...}} elements,
    plus a separate id->raw-markdown-body map (rendered client-side by marked.js,
    so no server-side markdown parsing is needed here)."""
    fm_by_id = {}
    for path in iter_markdown_files(bundle):
        if path.name in RESERVED:
            continue
        fm, body = split_frontmatter(path.read_text(encoding="utf-8"))
        if not fm.get("type"):
            continue
        fm_by_id[concept_id(path, bundle)] = (fm, body)

    types = sorted({fm["type"] for fm, _ in fm_by_id.values()})
    color_by_type = {t: (_PALETTE[i] if i < len(_PALETTE) else _OTHER_COLOR) for i, t in enumerate(types)}

    nodes = []
    bodies = {}
    for cid, (fm, body) in fm_by_id.items():
        desc = str(fm.get("description", ""))
        nodes.append({
            "data": {
                "id": cid,
                "label": str(fm.get("title", cid)),
                "type": str(fm["type"]),
                "color": color_by_type[str(fm["type"])],
                "size": 30 + min(60, len(desc) // 4),
                "description": desc,
                "resource": str(fm.get("resource", "")),
                "tags": [str(t) for t in (fm.get("tags") or [])],
            }
        })
        bodies[cid] = body

    edges = []
    seen_edges = set()
    for path in iter_markdown_files(bundle):
        if path.name in RESERVED:
            continue
        cid = concept_id(path, bundle)
        if cid not in fm_by_id:
            continue
        text = path.read_text(encoding="utf-8")
        for m in LINK_RE.finditer(text):
            target = m.group(2)
            if "://" in target or target.startswith(("#", "mailto:")) or not target.endswith(".md"):
                continue
            if target.startswith("/"):
                target_id = target.lstrip("/")[:-3]
            else:
                resolved = (path.parent / target).resolve()
                try:
                    target_id = resolved.relative_to(bundle).with_suffix("").as_posix()
                except ValueError:
                    continue
            if target_id in fm_by_id and target_id != cid:
                key = (cid, target_id)
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append({"data": {"id": f"{cid}__{target_id}", "source": cid, "target": target_id}})

    return {"nodes": nodes, "edges": edges, "bodies": bodies, "types": types}


def cmd_visualize(args: argparse.Namespace) -> int:
    bundle = Path(args.bundle).resolve()
    if not bundle.is_dir():
        sys.exit(f"Bundle folder not found: {bundle}")
    out = Path(args.out) if args.out else bundle / "viz.html"
    name = args.name or bundle.name

    graph = _build_graph(bundle)
    if not graph["nodes"]:
        sys.exit("No concept files with a valid 'type' found -- nothing to visualize.")

    missing = [f for f in ("viz_template.html", "viz.css", "viz.js", "cytoscape.min.js", "marked.min.js")
               if not (_ASSETS / f).is_file()]
    if missing:
        sys.exit(f"Missing vendored viz asset(s) in {_ASSETS}: {', '.join(missing)}")

    template = (_ASSETS / "viz_template.html").read_text(encoding="utf-8")
    html_out = (
        template
        .replace("/*__CYTOSCAPE_JS__*/", (_ASSETS / "cytoscape.min.js").read_text(encoding="utf-8"))
        .replace("/*__MARKED_JS__*/", (_ASSETS / "marked.min.js").read_text(encoding="utf-8"))
        .replace("/*__VIZ_CSS__*/", (_ASSETS / "viz.css").read_text(encoding="utf-8"))
        .replace("/*__VIZ_JS__*/", (_ASSETS / "viz.js").read_text(encoding="utf-8"))
        .replace("__BUNDLE_NAME__", json.dumps(name))
        .replace("__BUNDLE_DATA__", json.dumps(graph))
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_out, encoding="utf-8")
    print(f"Wrote {len(graph['nodes'])} node(s), {len(graph['edges'])} edge(s) -> {out}")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Validate a bundle against OKF v0.1 conformance rules.")
    p_check.add_argument("--bundle", required=True)
    p_check.set_defaults(func=cmd_check)

    p_viz = sub.add_parser("visualize", help="Render a bundle as a self-contained interactive HTML graph.")
    p_viz.add_argument("--bundle", required=True)
    p_viz.add_argument("--out", default=None, help="Output HTML path (default: <bundle>/viz.html)")
    p_viz.add_argument("--name", default=None, help="Display name (default: bundle directory name)")
    p_viz.set_defaults(func=cmd_visualize)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
