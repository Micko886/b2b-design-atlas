"""V110: attach reviewed translations to immutable published website records.
No account, CMS draft, URL, ID, image or relationship is changed.
"""
from pathlib import Path
from curate_editorial_v76 import read,write,SITES

BASE=Path(__file__).resolve().parent
def main():
    report=read(BASE/"reports"/"site-translations-v110.json")
    source=read(BASE/"app"/"source_index.json")
    records=report["records"]
    revised=report["revised_summary_en"]
    assert len(records)==85 and set(revised)==set(SITES)
    sites={row["id"]:row for row in source["sites"]}
    for slug,entry in records.items():
        row=sites[slug]
        old=entry["source"]
        zh=entry["zh"]
        assert old["id"]==slug and set(zh)==set(old)-{"id"}
        for key,value in old.items():
            if key=="summary" and slug in revised:
                assert row[key]==SITES[slug][1],(slug,key,"edited source changed")
            else:
                assert row.get(key)==value,(slug,key,"archived source changed")
        if slug in revised:
            # The six existing V76 summaries are the authoritative Chinese originals.
            # Preserve that exact text and normalize only their other text fields.
            english={k:v for k,v in old.items() if k!="id"}
            english["summary"]=revised[slug]
            zh={**zh,"summary":row["summary"]}
            row.update(zh)
            row["source_locale"]="zh"
            row["translations"]={"en":english}
        else:
            row["source_locale"]="en"
            row["translations"]={"zh":zh}
    write(BASE/"app"/"source_index.json",source)
    print("V110 installed",len(records),"website translation pairs; retained",len(revised),"V76 expanded summaries")
if __name__=="__main__":main()
