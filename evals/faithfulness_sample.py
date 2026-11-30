"""Faithfulness spot-check, step 1: sample claims and attach the source text the agent saw.

Draws 20 cited appendix lines (no user-provided / AI analysis / recommendation tag) from the six
graph briefings in the README table and attaches, per citation, the cached Tavily snippet
(backend/.tavily_cache, git-ignored, needs TAVILY_CACHE_DIR runs) or the knowledge-base section.
Step 2 is a reviewer's verdict per claim; results: evals/results/20261130-faithfulness_check.json.

    python evals/faithfulness_sample.py . sample.json
"""
import glob, json, random, re, sys
from pathlib import Path

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
RUNS = ["2026-11-15_snowflake_graph.md", "2026-11-11_monday_graph.md", "2026-11-11_quantalake_graph.md",
        "2026-11-11_wix_graph.md", "2026-11-13_siemens_graph.md", "2026-11-13_databricks_graph.md"]
PER_CASE = {"snowflake": 4, "monday": 3, "quantalake": 3, "wix": 3, "siemens": 4, "databricks": 3}
TAGS_SKIP = ("user-provided", "AI analysis", "recommendation", "missing", "מידע מהמשתמש", "ניתוח AI", "המלצה", "חסר")

# URL -> all snippets the agent could see (Tavily cache)
web = {}
for f in glob.glob(str(ROOT / "backend/.tavily_cache/*.json")):
    for r in json.load(open(f, encoding="utf-8")).get("results", []):
        txt = r.get("raw_content") or r.get("content") or ""
        web.setdefault(r["url"], [])
        if txt and txt not in web[r["url"]]:
            web[r["url"]].append(txt)

def kb_section(fname, path):
    text = (ROOT / "rag_knowledge_base" / fname).read_text(encoding="utf-8")
    last = path.split(">")[-1].strip()
    m = re.search(r"^#+\s*" + re.escape(last) + r"\s*$", text, re.M)
    if not m:
        return None
    level = len(re.match(r"#+", text[m.start():]).group())
    rest = text[m.end():]
    nxt = re.search(r"^#{1,%d}\s" % level, rest, re.M)
    return rest[: nxt.start() if nxt else len(rest)].strip()

random.seed(7)
sample, stats = [], {}
for run in RUNS:
    case = run.split("_")[1]
    md = (ROOT / "evals/agent_runs" / run).read_text(encoding="utf-8")
    body, src_block = re.split(r"^## (?:Sources|מקורות)\s*$", md, flags=re.M)
    sources = {}
    for line in src_block.splitlines():
        m = re.match(r"\[(\d+)\]\s+(.*)", line.strip())
        if m:
            sources[m.group(1)] = m.group(2)
    claims, section = [], ""
    for line in re.split(r"^## (?:Detailed appendix|נספח מפורט)\s*$", body, flags=re.M)[1].splitlines():
        if line.startswith("### "):
            section = line[4:].strip()
        s = line.strip()
        if not s.startswith("- ") or any(t in s for t in TAGS_SKIP):
            continue
        cites = re.findall(r"\[(\d+(?:,\s*\d+)*)\]", s)
        ids = [i.strip() for c in cites for i in c.split(",")]
        if ids:
            claims.append((section, s[2:], ids))
    usable = []
    for section, text, ids in claims:
        evid, ok = [], True
        for i in ids:
            src = sources.get(i, "")
            if src.startswith(("Internal:", "פנימי:")):
                m = re.match(r"(?:Internal|פנימי):\s*(\S+)\s*§\s*(.*)", src)
                sec = kb_section(m.group(1), m.group(2)) if m else None
                ok &= sec is not None
                evid.append({"id": i, "source": src, "text": sec})
            else:
                url = src.rsplit(", ", 1)[-1].strip()
                snips = web.get(url)
                ok &= bool(snips)
                evid.append({"id": i, "source": src, "text": "\n---\n".join(snips) if snips else None})
        if ok:
            usable.append({"case": case, "run": run, "section": section, "claim": text, "evidence": evid})
    stats[case] = {"factual_claims": len(claims), "all_sources_in_cache": len(usable)}
    sample += random.sample(usable, min(PER_CASE[case], len(usable)))

OUT.write_text(json.dumps({"stats": stats, "sample": sample}, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(stats, indent=1), len(sample))
