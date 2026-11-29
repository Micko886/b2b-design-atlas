"""K10 read-only keyword research snapshot; never writes published SEO or ranking data."""
import csv,json,unicodedata
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path

REPORTS=Path(__file__).resolve().parents[1]/"reports"

def key(language,keyword):
    return language, " ".join(unicodedata.normalize("NFKC",keyword).casefold().split())

@lru_cache(maxsize=1)
def snapshot():
    with (REPORTS/"keyword-candidates-k02.csv").open(encoding="utf-8",newline="") as f:
        candidates=list(csv.DictReader(f))
    mapping=json.loads((REPORTS/"keyword-page-map-k05.json").read_text(encoding="utf-8"))
    review=json.loads((REPORTS/"keyword-review-k03.json").read_text(encoding="utf-8"))
    decisions={key(x["language"],x["keyword"]):x for x in mapping["decisions"]}
    evidence=defaultdict(list)
    for m in review["metrics"]:
        evidence[key(m["language"],m["keyword"])].append({k:m.get(k) for k in ("market","provider","period","volume","kd","cpc","currency","paid_competition_pct","url","note","retrieved","market_match","confidence")})
    samples={key(x["language"],x["keyword"]):x for x in review["samples"]}
    rows=[]
    seen=set()
    for r in candidates+mapping["additional"]:
        k=key(r["language"],r["keyword"])
        if k in seen:raise ValueError("duplicate research keyword")
        seen.add(k)
        d=decisions.get(k,{})
        extra=k not in decisions
        obs=evidence.get(k,[])
        rows.append({"keyword":r["keyword"],"language":r["language"],"market":r["market"],
            "level":r.get("level") or ("core" if r.get("role")=="primary" else "secondary"),
            "formula":r.get("formula") or "curated","cluster":r.get("cluster") or "editorial",
            "priority":r.get("priority") or "P1","intent":r.get("intent") or "editorial",
            "state":d.get("state","mapped_draft" if extra else "unmapped_research"),
            "target_url":d.get("target_url") or (r.get("target_url") if extra else None),
            "role":d.get("role") or (r.get("role") if extra else None),
            "evidence":obs,"serp_sample":k in samples,"validation":"pending",
            "has_market_reference":any(m.get("market")==r["market"] for m in obs)})
    if len(candidates)!=mapping["candidates"] or len(decisions)!=len(candidates):
        raise ValueError("research snapshot mismatch")
    rows.sort(key=lambda r:(r["priority"],r["role"]!="primary",r["language"]!="en",r["keyword"].casefold()))
    return rows

def search(q="",language="all",level="all",state="all",priority="all",formula="all",evidence="all",offset=0,limit=25):
    rows=snapshot()
    query=key("",q)[1]
    choices={"language":language,"level":level,"state":state,"priority":priority,"formula":formula}
    matched=[r for r in rows if all(v=="all" or r[k]==v for k,v in choices.items())
        and (not query or query in key("", " ".join(str(r.get(k) or "") for k in ("keyword","cluster","target_url","formula")))[1])
        and (evidence=="all" or (evidence=="reference" and r["has_market_reference"]) or (evidence=="pending" and not r["has_market_reference"]))]
    return {"total":len(rows),"matched":len(matched),"offset":offset,"limit":limit,"items":matched[offset:offset+limit],
        "summary":{"languages":dict(Counter(r["language"] for r in rows)),"mapped":sum(bool(r["target_url"]) for r in rows),
            "market_references":sum(r["has_market_reference"] for r in rows),"direct_verified":0,
            "stretch":sum(r["level"]=="stretch" for r in rows)},
        "filters":{k:sorted({r[k] for r in rows}) for k in choices},"read_only":True}
