"""Compile docs/*.md into frontend/tech.html formatted exclusively with frontend/style.css.

Zero external dependencies. Run after editing files in docs/:
    python scripts/build_docs.py
"""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
OUT_PATH = ROOT / "frontend" / "tech.html"

DOC_SPECS = [
    ("rttracelog", "RTTraceLog", DOCS_DIR / "RTTRACELOG.md"),
    ("concept-delta-memory", "Concept Delta Memory", DOCS_DIR / "CONCEPT_DELTA_MEMORY.md"),
]

INLINE_RE = re.compile(
    r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))"
)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def render_inline(text: str) -> str:
    parts = []
    pos = 0
    for m in INLINE_RE.finditer(text):
        if m.start() > pos:
            parts.append(html.escape(text[pos:m.start()]))
        tok = m.group(0)
        if tok.startswith("`"):
            parts.append(f"<code>{html.escape(tok[1:-1])}</code>")
        elif tok.startswith("**"):
            parts.append(f"<strong>{html.escape(tok[2:-2])}</strong>")
        elif tok.startswith("*"):
            parts.append(f"<em>{html.escape(tok[1:-1])}</em>")
        elif tok.startswith("["):
            inner = re.match(r"\[([^\]]+)\]\(([^)]+)\)", tok)
            if inner:
                label, href = html.escape(inner.group(1)), html.escape(inner.group(2), quote=True)
                parts.append(f'<a href="{href}">{label}</a>')
        pos = m.end()
    if pos < len(text):
        parts.append(html.escape(text[pos:]))
    return "".join(parts)


def md_to_html(md_text: str, id_prefix: str) -> str:
    lines = md_text.splitlines()
    out = []
    i = 0
    n = len(lines)

    def is_table_sep(line: str) -> bool:
        s = line.strip()
        if "|" not in s:
            return False
        cells = [c.strip() for c in s.strip("|").split("|")]
        return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c) for c in cells)

    def split_row(line: str) -> list:
        return [c.strip() for c in line.strip().strip("|").split("|")]

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            i += 1
            code_lines = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # closing fence
            cls = f' class="lang-{html.escape(lang)}"' if lang else ""
            out.append(f"<pre class=\"doc-code\"><code{cls}>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        # Heading (h1 in doc becomes h2 inside the article section)
        hm = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if hm:
            lvl = min(4, len(hm.group(1)) + 1)
            raw = hm.group(2).strip()
            hid = f"{id_prefix}-{slugify(raw)}"
            if len(hm.group(1)) == 1:
                out.append(f'<h2 id="{id_prefix}">{render_inline(raw)}</h2>')
            else:
                out.append(f'<h{lvl} id="{hid}">{render_inline(raw)}</h{lvl}>')
            i += 1
            continue

        # Table
        if "|" in stripped and i + 1 < n and is_table_sep(lines[i + 1]):
            headers = split_row(stripped)
            i += 2
            rows = []
            while i < n and lines[i].strip() and "|" in lines[i]:
                rows.append(split_row(lines[i]))
                i += 1
            thead = "".join(f"<th>{render_inline(h)}</th>" for h in headers)
            tbody = "".join(
                "<tr>" + "".join(f"<td>{render_inline(c)}</td>" for c in r) + "</tr>"
                for r in rows
            )
            out.append(f'<div class="doc-table-wrap"><table class="doc-table"><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table></div>')
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lines[i]).strip())
                i += 1
            out.append("<ul class=\"doc-list\">" + "".join(f"<li>{render_inline(it)}</li>" for it in items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip())
                i += 1
            out.append("<ol class=\"doc-list\">" + "".join(f"<li>{render_inline(it)}</li>" for it in items) + "</ol>")
            continue

        # Paragraph
        para = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith("#")
                or nxt.startswith("```")
                or re.match(r"^[-*]\s+", nxt)
                or re.match(r"^\d+\.\s+", nxt)
                or ("|" in nxt and i + 1 < n and is_table_sep(lines[i + 1]))
            ):
                break
            para.append(nxt)
            i += 1
        out.append(f"<p>{render_inline(' '.join(para))}</p>")

    return "\n      ".join(out)


ARCH_SVG = """<svg class="arch-svg" viewBox="0 0 920 310" role="img" aria-label="TeachRT real-time pipeline diagram">
          <defs>
            <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 1 1 L 9 5 L 1 9 z" class="arch-arrow-head"/>
            </marker>
          </defs>

          <!-- Top row: signal ingestion & estimation -->
          <rect x="20" y="28" width="160" height="72" rx="8" class="arch-box"/>
          <text x="100" y="57" text-anchor="middle" class="arch-title">EEG / Sim Source</text>
          <text x="100" y="78" text-anchor="middle" class="arch-sub">8 ch · 250 Hz uV</text>

          <line x1="180" y1="64" x2="224" y2="64" class="arch-line" marker-end="url(#arr)"/>

          <rect x="230" y="28" width="176" height="72" rx="8" class="arch-box"/>
          <text x="318" y="57" text-anchor="middle" class="arch-title">Window &amp; FFT</text>
          <text x="318" y="78" text-anchor="middle" class="arch-sub">2 s win · 5 band features</text>

          <line x1="406" y1="64" x2="450" y2="64" class="arch-line" marker-end="url(#arr)"/>

          <rect x="456" y="28" width="194" height="72" rx="8" class="arch-box arch-box-accent"/>
          <text x="553" y="57" text-anchor="middle" class="arch-title">State Estimator</text>
          <text x="553" y="78" text-anchor="middle" class="arch-sub">10 s z-calib · confused / aha</text>

          <line x1="650" y1="64" x2="704" y2="64" class="arch-line" marker-end="url(#arr)"/>

          <rect x="710" y="28" width="190" height="72" rx="8" class="arch-box"/>
          <text x="805" y="57" text-anchor="middle" class="arch-title">Adaptation Policy</text>
          <text x="805" y="78" text-anchor="middle" class="arch-sub">4 s sustain · 25 s cooldown</text>

          <!-- Branches down from Estimator & Policy -->
          <path d="M 505 100 L 505 144 L 160 144 L 160 184" class="arch-line" fill="none" marker-end="url(#arr)"/>
          <path d="M 553 100 L 553 184" class="arch-line" fill="none" marker-end="url(#arr)"/>
          <line x1="805" y1="100" x2="805" y2="184" class="arch-line" marker-end="url(#arr)"/>

          <!-- Bottom row: persistence, memory, explainer -->
          <rect x="20" y="190" width="280" height="92" rx="8" class="arch-box"/>
          <text x="160" y="220" text-anchor="middle" class="arch-title">RTTraceLog</text>
          <text x="160" y="241" text-anchor="middle" class="arch-sub">4-tier JSONL · swinging-door keyframes</text>
          <text x="160" y="261" text-anchor="middle" class="arch-sub">Feeds instructor analytics &amp; timelines</text>

          <rect x="348" y="190" width="284" height="92" rx="8" class="arch-box arch-box-violet"/>
          <text x="490" y="220" text-anchor="middle" class="arch-title">Concept Delta Memory</text>
          <text x="490" y="241" text-anchor="middle" class="arch-sub">Fixed K = 6 prototypes / channel</text>
          <text x="490" y="261" text-anchor="middle" class="arch-sub">Compact O(K) context per student</text>

          <line x1="632" y1="236" x2="684" y2="236" class="arch-line" marker-end="url(#arr)"/>

          <rect x="690" y="190" width="210" height="92" rx="8" class="arch-box arch-box-accent"/>
          <text x="795" y="220" text-anchor="middle" class="arch-title">Explainer &amp; Client</text>
          <text x="795" y="241" text-anchor="middle" class="arch-sub">Gemini -> authored -> fallback</text>
          <text x="795" y="261" text-anchor="middle" class="arch-sub">Streamed over WebSocket</text>
        </svg>"""


def build() -> Path:
    sections = []
    toc_links = []
    for slug, label, path in DOC_SPECS:
        md = path.read_text(encoding="utf-8")
        rendered = md_to_html(md, slug)
        toc_links.append(f'<a class="doc-jump" href="#{slug}">{html.escape(label)}</a>')
        sections.append(
            f'    <article class="card doc-article" aria-labelledby="{slug}">\n'
            f'      <div class="doc-source">Source: <code>docs/{html.escape(path.name)}</code></div>\n'
            f'      {rendered}\n'
            f'    </article>'
        )

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>TeachRT · Understand the tech</title>
  <script>try{{document.documentElement.dataset.theme=localStorage.getItem('trt-theme')||'light'}}catch(e){{document.documentElement.dataset.theme='light'}}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&family=JetBrains+Mono:wght@400;500;600&display=swap">
  <link rel="stylesheet" href="/style.css?v=5">
</head>
<body>
  <main class="page doc-page">
    <div class="doc-head">
      <div>
        <a class="back-link small" href="/">← Back to library</a>
        <h1>How TeachRT works</h1>
        <p class="muted">TeachRT estimates cognitive state every 0.5 s from a sliding 2 s EEG window, logs bounded-error session traces with RTTraceLog, and passes fixed-size learner context from Concept Delta Memory when generating alternative explanations.</p>
      </div>
    </div>

    <section class="card arch-card" aria-label="System architecture">
      <div class="panel-head">
        <h3>Real-time pipeline</h3>
        <span class="spacer"></span>
        <span class="tiny muted">Raw EEG stays in memory and is never persisted</span>
      </div>
      <div class="arch-wrap">
        {ARCH_SVG}
      </div>
      <div class="doc-jumps">
        <span class="tiny muted">Technical notes:</span>
        {' '.join(toc_links)}
      </div>
    </section>

{chr(10).join(sections)}
  </main>
  <script src="/common.js?v=5"></script>
  <script>TRT.nav({{ active: 'tech' }});</script>
</body>
</html>
"""
    OUT_PATH.write_text(page, encoding="utf-8")
    return OUT_PATH


if __name__ == "__main__":
    out = build()
    print(f"Built {out.relative_to(ROOT)} from {len(DOC_SPECS)} docs.")
