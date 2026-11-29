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


def reviewed_history(db):
    """Load approved research only. Same-date discrepancies remain visible, never silently averaged."""
    batches=db.all("SELECT id,rows_json,reviewed_at FROM atlas_keyword_import_batches WHERE status='reviewed' ORDER BY reviewed_at,id")
    history=defaultdict(list)
    for batch in batches:
        for row in json.loads(batch["rows_json"]):
            history[key(row["language"],row["keyword"])].append({**row,"batch_id":batch["id"],"reviewed_at":batch["reviewed_at"],"confidence":"reviewed_import_unverified"})
    return history

def metric_series(observations):
    groups=defaultdict(list)
    for r in observations:
        if r.get("confidence")!="reviewed_import_unverified":continue
        ident=(r["market"],r["engine"],r["provider"].casefold(),r.get("currency") or "")
        groups[ident].append(r)
    result=[]
    for ident,rows in sorted(groups.items()):
        dates=defaultdict(list)
        for row in rows:dates[row["observed_at"]].append(row)
        points=[]
        metrics=("volume","kd","cpc","paid_competition_pct")
        for day,items in sorted(dates.items()):
            distinct={tuple(x.get(m) for m in metrics) for x in items}
            conflict=len(distinct)>1
            points.append({"date":day,"conflict":conflict,**{m:None if conflict else items[0].get(m) for m in metrics},"observations":len(items)})
        latest=points[-1];previous=points[-2] if len(points)>1 else None
        delta={m:round(latest[m]-previous[m],6) if previous and latest[m] is not None and previous[m] is not None else None for m in metrics}
        result.append({"market":ident[0],"engine":ident[1],"provider":rows[0]["provider"],"currency":ident[3] or None,"latest":latest,"previous":previous,"delta":delta,"points":points})
    return result

def with_reviewed(history):
    rows=[]
    for base in snapshot():
        obs=history.get(key(base["language"],base["keyword"]),[])
        rows.append({**base,"reviewed_count":len(obs),"has_reviewed":bool(obs),
            "has_reviewed_market":any(r["market"]==base["market"] for r in obs),
            "evidence":base["evidence"]+sorted(obs,key=lambda r:(r["observed_at"],r["reviewed_at"],r["batch_id"]),reverse=True)[:3]})
    return rows

def search(q="",language="all",level="all",state="all",priority="all",formula="all",evidence="all",offset=0,limit=25,history=None):
    rows=with_reviewed(history or {})
    query=key("",q)[1]
    choices={"language":language,"level":level,"state":state,"priority":priority,"formula":formula}
    matched=[r for r in rows if all(v=="all" or r[k]==v for k,v in choices.items())
        and (not query or query in key("", " ".join(str(r.get(k) or "") for k in ("keyword","cluster","target_url","formula")))[1])
        and (evidence=="all" or (evidence=="reference" and r["has_market_reference"]) or (evidence=="pending" and not r["has_market_reference"] and not r["has_reviewed_market"]) or (evidence=="reviewed" and r["has_reviewed"]))]
    return {"total":len(rows),"matched":len(matched),"offset":offset,"limit":limit,"items":matched[offset:offset+limit],
        "summary":{"languages":dict(Counter(r["language"] for r in rows)),"mapped":sum(bool(r["target_url"]) for r in rows),
            "market_references":sum(r["has_market_reference"] for r in rows),"direct_verified":0,"reviewed_keywords":sum(r["has_reviewed"] for r in rows),"reviewed_observations":sum(r["reviewed_count"] for r in rows),
            "stretch":sum(r["level"]=="stretch" for r in rows)},
        "filters":{k:sorted({r[k] for r in rows}) for k in choices},"read_only":True}
