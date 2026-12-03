"""Write data/documentation/*.md and catalog.json from measured facts."""
import hashlib
import json

from ml.data_ingestion.builders import BUILDERS
from ml.data_ingestion.catalog import DATASETS, REJECTED, SEARCH_LOG
from ml.paths import DOCS, RAW
from ml.training.specs import SPECS


def main():
    DOCS.mkdir(parents=True, exist_ok=True)
    out = []
    for id_, d in DATASETS.items():
        files = []
        for pat in d["files"]:
            for f in sorted((RAW / id_).glob(pat)):
                files.append({"file": f.name, "bytes": f.stat().st_size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()})
        tables = []
        for s in SPECS:
            if s.dataset != id_:
                continue
            df = BUILDERS[s.builder]()
            cols = {**s.num, **s.cat, s.target: f"TARGET: {s.target_label} ({s.unit})"}
            tables.append({"model_id": s.id, "rows": len(df), "target": s.target, "target_label": s.target_label, "unit": s.unit,
                           "missing_total": int(df[list(cols)].isna().sum().sum()), "duplicates": int(df[list(cols)].duplicated().sum()),
                           "columns": [{"name": c, "label": l, "missing": int(df[c].isna().sum()), "unique": int(df[c].nunique()),
                                        "min": float(df[c].min()) if c not in s.cat else None, "max": float(df[c].max()) if c not in s.cat else None,
                                        "mean": float(df[c].mean()) if c not in s.cat else None} for c, l in cols.items()]})
        out.append({"id": id_, **{k: v for k, v in d.items() if k != "files"}, "files": files, "tables": tables})
        md = [f"# {d['name']}", "", f"- Process: {d['process']}", f"- Category: {d['category']} (real measured data)", f"- Source: {d['url']}",
              f"- Publisher: {d['publisher']}", f"- Licence: {d['license']}", "", d["description"], "", "## Files (raw, never modified)",
              *[f"- `{f['file']}` {f['bytes']:,} bytes, sha256 `{f['sha256'][:16]}...`" for f in files],
              "", "## Preprocessing", *[f"- {p}" for p in d["preprocessing"]], "", "## Known limitations", *[f"- {p}" for p in d["limitations"]]]
        for t in tables:
            md += ["", f"## Modelling table `{t['model_id']}`: {t['rows']} rows, {t['missing_total']} missing values, {t['duplicates']} duplicates", "",
                   "| Column | Meaning | Missing | Unique | Min | Max |", "|---|---|---|---|---|---|",
                   *[f"| {c['name']} | {c['label']} | {c['missing']} | {c['unique']} | {'' if c['min'] is None else round(c['min'], 4)} | {'' if c['max'] is None else round(c['max'], 4)} |" for c in t["columns"]]]
        (DOCS / f"{id_}.md").write_text("\n".join(md), encoding="utf-8")
    (DOCS / "catalog.json").write_text(json.dumps({"datasets": out, "rejected": REJECTED, "search_log": SEARCH_LOG}, indent=1), encoding="utf-8")
    (DOCS / "REJECTED.md").write_text(
        "# Datasets examined and rejected\n\n" + "\n".join(f"- **{r['name']}** ({r['process']}): {r['reason']} Source: {r['url']}" for r in REJECTED)
        + "\n\n# Processes without usable data\n\n" + "\n".join(f"- **{k}**: {v}" for k, v in SEARCH_LOG.items()), encoding="utf-8")
    print(len(out), "datasets documented")


if __name__ == "__main__":
    main()
