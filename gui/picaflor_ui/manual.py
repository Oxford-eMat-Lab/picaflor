"""The manual: two read-only mounts, the navigation bar and the assignment of the engine pages to the five parts.

``/manual/`` is the built user guide of the interface (``gui/manual``), ``/manual/engine/`` the documentation of the
engine as it is built in ``docs/_build/html``. Nothing is copied: the server reads the files where they are.
"""
from __future__ import annotations

import fnmatch
import html
import json
import os
import re

GUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(GUI)
#: an installed program (Gate G40) carries the parts file and the two built manuals inside the package, in ``_data``
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_data")
PARTS_FILE = os.path.join(GUI, "manual", "parts.json")
if not os.path.isfile(PARTS_FILE) and os.path.isfile(os.path.join(DATA, "parts.json")):
    PARTS_FILE = os.path.join(DATA, "parts.json")


def _packaged(name, repo_path):
    """The repository's folder when it is there, else the copy in the package's ``_data`` (an installed program)."""
    alt = os.path.join(DATA, name)
    return alt if not os.path.isdir(repo_path) and os.path.isdir(alt) else repo_path
BAR_ID = "picaflor-manual-bar"
BAR_CSS = "/manualbar.css"

MIME = {".html": "text/html", ".htm": "text/html", ".css": "text/css", ".js": "application/javascript",
        ".json": "application/json", ".txt": "text/plain", ".png": "image/png", ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg", ".gif": "image/gif", ".svg": "image/svg+xml", ".ico": "image/x-icon",
        ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf", ".eot": "application/vnd.ms-fontobject",
        ".map": "application/json", ".webmanifest": "application/manifest+json", ".inv": "application/octet-stream",
        ".csv": "text/csv", ".ipynb": "application/json", ".pdf": "application/pdf"}

MANUAL_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
              "style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data: https://cdn.jsdelivr.net; "
              "connect-src 'self'")


def load_parts(path=None):
    with open(path or PARTS_FILE, encoding="utf-8") as fh:
        return json.load(fh)


def manual_root():
    return os.environ.get("picaflor_MANUAL_ROOT") or _packaged("manual", os.path.join(GUI, "manual", "_build", "html"))


def engine_root():
    return os.environ.get("picaflor_ENGINE_DOCS") or _packaged("engine_docs", os.path.join(REPO, "docs", "_build", "html"))


def engine_sources():
    return os.environ.get("picaflor_ENGINE_SOURCES") or os.path.join(REPO, "docs")


# -- paths ------------------------------------------------------------------------------------------------------------
def split_url(path):
    """('/manual/engine/x.html') -> ('engine', 'x.html'); ('/manual/ui/') -> ('manual', 'ui/')."""
    rel = path[len("/manual/"):]
    if rel == "engine" or rel.startswith("engine/"):
        return "engine", rel[len("engine/"):] if rel != "engine" else ""
    return "manual", rel


def safe_file(root, rel):
    """The file inside ``root`` that ``rel`` names, or None. Refuses anything that leaves the root."""
    if "\0" in rel or "\\" in rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        return None
    parts = rel.split("/")
    if any(p == ".." for p in parts):
        return None
    root_real = os.path.realpath(root)
    if not os.path.isdir(root_real):
        return None
    full = os.path.realpath(os.path.join(root_real, *[p for p in parts if p]))
    if full != root_real and not full.startswith(root_real + os.sep):
        return None
    return full


def content_type(full):
    ext = os.path.splitext(full)[1].lower()
    ct = MIME.get(ext, "application/octet-stream")
    if ct.startswith("text/") or ct in ("application/javascript", "application/json"):
        ct += "; charset=utf-8"
    return ct


# -- parts ------------------------------------------------------------------------------------------------------------
def _glob_re(glob):
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**", i):
            out += ".*"; i += 2
        elif glob[i] == "*":
            out += "[^/]*"; i += 1
        elif glob[i] == "?":
            out += "[^/]"; i += 1
        else:
            out += re.escape(glob[i]); i += 1
    return re.compile("^" + out + "$")


def rule_matches(rule, stem):
    if any(_glob_re(g).match(stem) for g in rule.get("exclude", [])):
        return False
    return any(_glob_re(g).match(stem) for g in rule["globs"])


def part_of_stem(stem, parts=None):
    """The part id of an engine page (its path without the ending), or None; more than one rule is a fault."""
    parts = parts or load_parts()
    ids = {r["part"] for r in parts["rules"] if rule_matches(r, stem)}
    return ids.pop() if len(ids) == 1 else None


def part_of_url(path, parts=None):
    parts = parts or load_parts()
    which, rel = split_url(path)
    rel = rel.split("#")[0]
    if which == "engine":
        if rel == "" or rel.endswith("/"):
            rel += "index.html"
        if not rel.endswith(".html"):
            return None
        return part_of_stem(rel[:-5], parts)
    if rel.startswith("ui/"):
        return "ui"
    m = re.fullmatch(r"part_([a-z]+)\.html", rel)
    if m and any(p["id"] == m.group(1) for p in parts["parts"]):
        return m.group(1)
    return None


def source_stems(docs_dir=None):
    """The pages of the engine documentation as written (Markdown and notebooks), as paths without the ending."""
    docs_dir = docs_dir or engine_sources()
    out = []
    for dp, dn, fn in os.walk(docs_dir):
        dn[:] = sorted(d for d in dn if not d.startswith("_") and not d.startswith("."))
        for f in sorted(fn):
            if f.endswith((".md", ".ipynb")):
                rel = os.path.relpath(os.path.join(dp, f), docs_dir).replace(os.sep, "/")
                out.append(rel.rsplit(".", 1)[0])
    return sorted(set(out))


def built_stems(built_dir=None):
    built_dir = built_dir or engine_root()
    out = []
    if not os.path.isdir(built_dir):
        return out
    for dp, dn, fn in os.walk(built_dir):
        dn[:] = sorted(d for d in dn if d not in ("_static", "_sources", "_images", "_downloads"))
        for f in sorted(fn):
            if f.endswith(".html"):
                rel = os.path.relpath(os.path.join(dp, f), built_dir).replace(os.sep, "/")
                out.append(rel[:-5])
    return sorted(out)


def check_parts(docs_dir=None, built_dir=None, parts=None):
    """Problems of the assignment: [] when every page has exactly one part and every rule matches something."""
    parts = parts or load_parts()
    problems = []
    srcs = source_stems(docs_dir)
    built = built_stems(built_dir)
    ids = {p["id"] for p in parts["parts"]}
    for r in parts["rules"]:
        if r["part"] not in ids:
            problems.append(f"rule for an unknown part: {r['part']}")
    universe = sorted(set(srcs) | set(built))
    for stem in universe:
        hit = [(r["part"], r["section"]) for r in parts["rules"] if rule_matches(r, stem)]
        if not hit:
            if stem in srcs or not stem.startswith("_"):
                problems.append(f"not assigned: {stem}")
        elif len(hit) > 1:
            problems.append(f"assigned more than once: {stem} -> {hit}")
    for r in parts["rules"]:
        pool = built if r.get("built_only") else srcs
        if r.get("built_only") and not built:
            continue                                   # nothing built yet: these rules cannot be checked
        if not any(rule_matches(r, s) for s in pool):
            problems.append(f"the rule matches no page: {r['section']} {r['globs']}")
    return problems


# -- titles and order -------------------------------------------------------------------------------------------------
def page_title(docs_dir, stem):
    base = os.path.join(docs_dir, *stem.split("/"))
    if os.path.isfile(base + ".md"):
        with open(base + ".md", encoding="utf-8") as fh:
            fence = False
            for line in fh:
                if line.lstrip().startswith("```"):
                    fence = not fence
                if not fence and line.startswith("# "):
                    return re.sub(r"[`*]", "", line[2:].strip())
    elif os.path.isfile(base + ".ipynb"):
        try:
            with open(base + ".ipynb", encoding="utf-8") as fh:
                nb = json.load(fh)
            for c in nb.get("cells", []):
                if c.get("cell_type") == "markdown":
                    for line in "".join(c.get("source", [])).splitlines():
                        if line.startswith("# "):
                            return re.sub(r"[`*]", "", line[2:].strip())
        except (ValueError, OSError):
            pass
    return stem.rsplit("/", 1)[-1].replace("_", " ")


def toc_order(docs_dir, stems):
    """Position of each page in the toctrees of the engine's index files (the order the engine's own menu has)."""
    order, seen = [], set()
    index_files = sorted({s for s in stems if s.rsplit("/", 1)[-1] == "index"}, key=lambda s: (s.count("/"), s))
    for idx in index_files:
        d = idx.rsplit("/", 1)[0] if "/" in idx else ""
        p = os.path.join(docs_dir, *idx.split("/")) + ".md"
        if not os.path.isfile(p):
            continue
        text = open(p, encoding="utf-8").read()
        for blk in re.findall(r"```\{toctree\}\n(.*?)```", text, re.S):
            lines = [l.strip() for l in blk.splitlines()]
            glob = ":glob:" in lines
            for l in lines:
                if not l or l.startswith(":"):
                    continue
                name = re.sub(r"^.*<(.*)>$", r"\1", l)
                cands = [name] if not (glob and any(c in name for c in "*?[")) else \
                    sorted(s.rsplit("/", 1)[-1] for s in stems if (s.rsplit("/", 1)[0] if "/" in s else "") == d
                           and fnmatch.fnmatch(s.rsplit("/", 1)[-1], name))
                for c in cands:
                    st = (d + "/" + c) if d else c
                    if st in stems and st not in seen:
                        seen.add(st); order.append(st)
    return {s: i for i, s in enumerate(order)}


def part_listing(docs_dir=None, parts=None):
    """{part id: [(section, [(stem, title)])]} for the part pages; the order of the engine's own menu."""
    if docs_dir is None and not os.path.isdir(engine_sources()):
        info = bundle_info()                                 # an installed program: no sources; the listing made with the bundle
        if info and "parts" in info:
            return {k: [(sec, [tuple(p) for p in pages]) for sec, pages in v] for k, v in info["parts"].items()}
    docs_dir = docs_dir or engine_sources()
    parts = parts or load_parts()
    stems = source_stems(docs_dir)
    pos = toc_order(docs_dir, set(stems))
    out = {p["id"]: [] for p in parts["parts"]}
    for r in parts["rules"]:
        if r.get("built_only"):
            continue
        sel = [s for s in stems if rule_matches(r, s)]
        sel.sort(key=lambda s: (s.rsplit("/", 1)[-1] != "index", pos.get(s, 10_000), s))
        if sel:
            out[r["part"]].append((r["section"], [(s, "Documentation home" if s == "index" else page_title(docs_dir, s)) for s in sel]))
    return out


# -- the bar ----------------------------------------------------------------------------------------------------------
def bar_html(current, parts=None):
    parts = parts or load_parts()
    links = []
    for p in parts["parts"]:
        cur = ' aria-current="page"' if p["id"] == current else ""
        links.append(f'<a href="{p["url"]}"{cur}>{p["number"]}&nbsp;{html.escape(p["title"])}</a>')
    return (f'<div id="{BAR_ID}" role="navigation" aria-label="Manual">'
            f'<a class="pmb-back" href="/" title="Back to the picaflor page">&larr;&nbsp;picaflor</a>'
            f'<a class="pmb-home" href="{parts["root"]}" title="Contents of the manual">Manual</a>'
            f'<span class="pmb-parts">{"".join(links)}</span></div>')


_BODY = re.compile(rb"<body\b[^>]*>", re.I)
_HEAD_END = re.compile(rb"</head\s*>", re.I)


def inject_bar(body: bytes, current, parts=None) -> bytes:
    """The page with the bar after the opening of the body and its style sheet at the end of the head; no body: unchanged."""
    if BAR_ID.encode() in body:
        return body
    m = _BODY.search(body)
    if not m:
        return body
    out = body[:m.end()] + bar_html(current, parts).encode("utf-8") + body[m.end():]
    link = f'<link rel="stylesheet" href="{BAR_CSS}">'.encode()
    h = _HEAD_END.search(out)
    if h:
        out = out[:h.start()] + link + out[h.start():]
    else:
        m = _BODY.search(out)
        out = out[:m.start()] + link + out[m.start():]
    return out


# -- an installed program ----------------------------------------------------------------------------------------------
def bundle_info():
    """What the package's own copy of the manuals is (``_data/manual_bundle.json``, written by
    ``gui/tools/build_manual_bundle.py``: version, parts, what was left out), or None when the package has none."""
    try:
        with open(os.path.join(DATA, "manual_bundle.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def installed():
    """True for an installed program: no repository beside the package (neither ``docs`` nor ``gui/manual``) and no
    folder given by the environment. Since Gate G61 the package carries both built manuals (``_data/manual``,
    ``_data/engine_docs``), which ``manual_root`` and ``engine_root`` then give; only a package built without them
    (from a clone of the repository, where the built manuals are not kept) shows ``installed_page``."""
    if os.environ.get("picaflor_MANUAL_ROOT") or os.environ.get("picaflor_ENGINE_DOCS"):
        return False
    return not os.path.isdir(os.path.join(REPO, "docs")) and not os.path.isdir(os.path.join(GUI, "manual"))


def repository_url():
    """The repository's address as the installed package's metadata give it (``Project-URL: Repository``), or None."""
    try:
        from importlib import metadata
        for line in metadata.metadata("picaflor").get_all("Project-URL") or []:
            label, _, url = line.partition(",")
            if label.strip().lower() == "repository" and url.strip().startswith("https://"):
                return url.strip()
    except Exception:                                    # noqa: BLE001 - no metadata (a bundled program): no address
        pass
    return None


def installed_page():
    """The page of an installed program whose package was built without the manual: that it was, and where the manual
    is. No link into ``/manual/``."""
    url = repository_url()
    repo = (f'the picaflor repository, <a href="{html.escape(url)}" rel="noopener">{html.escape(url)}</a>' if url
            else "the picaflor repository")
    title = "This copy of picaflor was built without the manual"
    body = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="icon" href="/logo/favicon.ico">'
            f'<style>body{{font-family:Arial,sans-serif;margin:0;padding:24px 0 0;color:#222}}main{{max-width:46em;margin:0 auto;padding:0 1.2em}}'
            f'pre{{background:#f3f3f3;padding:.8em 1em;overflow-x:auto}}</style></head><body><main>'
            f'<p><a href="/">&larr;&nbsp;picaflor</a></p>'
            f'<h1>{title}</h1>'
            f'<p>The package of a picaflor release carries its manual, and this button then shows it (<code>python -m pip install '
            f'picaflor</code>). This copy was built from the sources without the built manual. The manual (user guide, physics '
            f'guide, tutorials and reference) is the folder <code>docs/</code> of {repo}.</p>'
            f'<p>The numbered limitations that warnings and messages name are on the pages <code>docs/limits.md</code> (L1, L2, &hellip;), '
            f'<code>docs/picaflor_s/limits.md</code> (LS1, &hellip;) and <code>docs/perovskite/limits.md</code> (LP1, &hellip;).</p>'
            f'<h2>Reading it as pages</h2><p>In a copy of the repository:</p>'
            f'<pre>python -m pip install -r docs/requirements.txt\npython -m sphinx -b html docs docs/_build/html</pre>'
            f'<p>and open <code>docs/_build/html/index.html</code>. The interface started from that copy '
            f'(<code>python gui/run_gui.py</code>) shows the built pages under its Manual button.</p></main></body></html>')
    return body.encode("utf-8")


# -- the page that says a part is not built ----------------------------------------------------------------------------
def not_built_page(which, parts=None):
    if installed():
        return installed_page()
    if which == "engine":
        title = "The picaflor documentation is not built"
        what = "the documentation of picaflor (user guide, physics guide, tutorials and reference)"
        build = ["python -m pip install -r docs\\requirements.txt", "python tools\\build_docs.py"]
        where = os.path.join("docs", "_build", "html")
    else:
        title = "The user guide of the interface is not built"
        what = "the user guide of the interface and the contents of the manual"
        build = ["python -m pip install -r docs\\requirements.txt", "python gui\\tools\\build_manual.py"]
        where = os.path.join("gui", "manual", "_build", "html")
    cmds = "\n".join(build)
    body = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<style>body{{font-family:Arial,sans-serif;margin:0;padding:56px 0 0;color:#222}}main{{max-width:46em;margin:0 auto;padding:0 1.2em}}'
            f'pre{{background:#f3f3f3;padding:.8em 1em;overflow-x:auto}}</style></head><body><main>'
            f'<h1>{title}</h1>'
            f'<p>This page needs {what}, which has to be built once on this computer. It is not built yet (the folder <code>{html.escape(where)}</code> is missing).</p>'
            f'<h2>Build</h2><p>In an Anaconda Prompt, from the repository root:</p><pre>{html.escape(cmds)}</pre>'
            f'<h2>Show</h2><p>Start the interface and open the manual with its button, or open this address again once the build has finished:</p>'
            f'<pre>python gui\\run_gui.py</pre>'
            f'<p>The manual is then at <code>http://127.0.0.1:8765{parts_root(parts)}</code>. The interface reads the built pages where they are; '
            f'it makes no copy.</p></main></body></html>')
    return body.encode("utf-8")


def parts_root(parts=None):
    return (parts or load_parts())["root"]
