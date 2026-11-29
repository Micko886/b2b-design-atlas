"""Attach reviewed module translations to the capture-verified published catalog."""
from pathlib import Path
from curate_editorial_v76 import read,write,MODULES_EDIT,MODULE_TRANSLATIONS_EN
BASE=Path(__file__).resolve().parent
def main():
    report=read(BASE/"reports"/"module-translations-v111.json")
    rows=read(BASE/"app"/"module_catalog.json")
    by_id={row["id"]:row for row in rows}
    records=report["records"]
    curated=report["curated_title_zh"]
    assert len(records)==157 and set(curated)==set(MODULES_EDIT)
    assert not set(records)&set(curated)
    for slug,entry in records.items():
        row=by_id[slug]
        old=entry["source"]
        zh=entry["zh"]
        assert old["id"]==slug and set(zh)=={"title","summary","lesson"}
        for key,value in old.items():
            assert row.get(key)==value,(slug,key,"archived module changed")
        row["source_locale"]="en"
        row["translations"]={"zh":zh}
    for slug,title in curated.items():
        row=by_id[slug]
        site,original,summary,lesson=MODULES_EDIT[slug]
        assert (row["site_id"],row["title"],row["summary"],row["lesson"])==(site,original,summary,lesson)
        assert row["translations"]["en"]==MODULE_TRANSLATIONS_EN[slug]
        row["title"]=title
        row["source_locale"]="zh"
    write(BASE/"app"/"module_catalog.json",rows)
    print("V111 installed",len(records),"module translation pairs and",len(curated),"curated Chinese titles")
if __name__=="__main__":main()
