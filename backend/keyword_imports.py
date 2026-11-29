"""K12: validated, append-only research imports; no changes to public SEO."""
import csv,io,json,re,math,hashlib
from datetime import date
from urllib.parse import urlsplit
from app import keyword_research

FIELDS=("keyword","language","market","engine","provider","observed_at","search_volume","kd","cpc","currency","paid_competition_pct","source_url")
MAX_ROWS=250
MAX_BYTES=256000
def template():
    return ",".join(FIELDS)+"\n"
def parse_import(raw):
    if not isinstance(raw,str) or len(raw.encode("utf-8"))>MAX_BYTES:raise ValueError("CSV 超过 256 KB。")
    reader=csv.DictReader(io.StringIO(raw.lstrip("\ufeff"),newline=""),strict=True)
    if tuple(reader.fieldnames or ())!=FIELDS:raise ValueError("CSV 表头不符合模板。")
    known={keyword_research.key(r["language"],r["keyword"]) for r in keyword_research.snapshot()}
    out=[];seen=set()
    def number(s,upper,integer=False):
        if s=="":return None
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",s):raise ValueError("指标必须为非负数字或留空")
        v=float(s)
        if not math.isfinite(v) or v>upper or (integer and not v.is_integer()):raise ValueError("指标超出允许范围")
        return int(v) if integer else v
    try:
        for row in reader:
            line=reader.line_num
            try:
                if None in row or any(v is None for v in row.values()):raise ValueError("列数不正确")
                r={k:v.strip() for k,v in row.items()}
                if len(out)>=MAX_ROWS:raise ValueError("每批最多 250 条")
                lang=r["language"];word=r["keyword"];market=r["market"].upper()
                if lang not in ("en","zh") or not word or len(word)>180 or keyword_research.key(lang,word) not in known:raise ValueError("关键词必须已登记且语言匹配")
                if not re.fullmatch(r"[A-Z]{2}(?:-[A-Z0-9]{2,8})?",market):raise ValueError("市场必须指定国家或地区代码，例如 US、CN、GB")
                if r["engine"] not in ("Google","Bing","Baidu"):raise ValueError("搜索引擎必须为 Google、Bing 或 Baidu")
                if not r["provider"] or len(r["provider"])>100:raise ValueError("必须提供数据供应商")
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",r["observed_at"]) or date.fromisoformat(r["observed_at"])>date.today():raise ValueError("观测日期无效或在未来")
                url=urlsplit(r["source_url"])
                if url.scheme!="https" or not url.hostname or url.username or url.password or len(r["source_url"])>500 or any(ord(c)<32 for c in r["source_url"]):raise ValueError("必须提供 HTTPS 数据来源链接")
                volume=number(r["search_volume"],1000000000,True);kd=number(r["kd"],100);cpc=number(r["cpc"],100000);paid=number(r["paid_competition_pct"],100)
                if all(x is None for x in (volume,kd,cpc,paid)):raise ValueError("至少提供一项指标")
                currency=r["currency"].upper()
                if (cpc is not None and not re.fullmatch(r"[A-Z]{3}",currency)) or (currency and not re.fullmatch(r"[A-Z]{3}",currency)):raise ValueError("CPC 必须附带三位币种代码")
                ident=(*keyword_research.key(lang,word),market,r["engine"],r["provider"].casefold(),r["observed_at"])
                if ident in seen:raise ValueError("批内存在重复观测")
                seen.add(ident)
                out.append({"keyword":word,"language":lang,"market":market,"engine":r["engine"],"provider":r["provider"],"observed_at":r["observed_at"],"volume":volume,"kd":kd,"cpc":cpc,"currency":currency or None,"paid_competition_pct":paid,"url":r["source_url"],"confidence":"imported_unverified"})
            except (ValueError,OverflowError) as e:raise ValueError("第 "+str(line)+" 行："+str(e)) from None
    except csv.Error as e:raise ValueError("CSV 格式错误："+str(e)) from None
    if not out:raise ValueError("没有可导入的观测记录。")
    return out

def digest(rows):
    canonical=[{**r,"keyword":keyword_research.key(r["language"],r["keyword"])[1],"provider":r["provider"].casefold()} for r in rows]
    values=sorted(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":")) for r in canonical)
    return hashlib.sha256("\n".join(values).encode()).hexdigest()
