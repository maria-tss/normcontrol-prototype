"""Детерминированное разрешение правил; конфликт не заменяется приоритетом."""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
PROFILE=json.loads((BASE/"profiles/demo.json").read_text(encoding="utf-8"))
SCENARIOS=json.loads((BASE/"profiles/scenarios.json").read_text(encoding="utf-8"))
SCHEMA_VERSION="1.1"
PRESENTATION={"id","clause","title","category","severity","fixable"}


def list_scenarios():
    return [{"id":k,"title":v["title"],"description":v["description"]} for k,v in SCENARIOS.items()]


def key_for(rule):
    kind=rule["kind"]
    if kind=="margin":
        return f"document.sections.*.{rule['field']}"
    if kind=="heading":
        return "document.heading.present."+rule["text"].strip().casefold()
    return f"document.{kind}"


def constraint(rule):
    return {k:v for k,v in rule.items() if k not in PRESENTATION}


def show_constraint(rule):
    if rule["kind"]=="margin":
        return f"{rule['mm']} мм"
    if rule["kind"]=="page":
        return f"{rule['width']} × {rule['height']} мм"
    if rule["kind"]=="heading":
        return rule["text"]
    if rule["kind"]=="table_columns":
        return f'{rule["columns"]} столбцов'
    if rule["kind"]=="body_style":
        return rule["style"]
    if rule["kind"]=="body_spacing":
        return f'{rule["multiple"]:g} строки'
    if rule["kind"]=="body_first_line":
        return f'{rule["mm"]:g} мм'
    return rule["title"]


def resolve(scenario="base"):
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")
    cfg=SCENARIOS[scenario]
    layers=[{"id":PROFILE["id"],"title":PROFILE["title"],"rules":PROFILE["rules"]},*cfg["layers"]]
    return resolve_layers(scenario, cfg["title"], cfg["description"], layers)


def resolve_layers(scenario, title, description, layers):
    groups={}
    id_targets={}
    for layer in layers:
        for declaration in layer["rules"]:
            r=deepcopy(declaration)
            key=key_for(r)
            previous_key=id_targets.setdefault(r["id"],key)
            if previous_key!=key:
                raise ValueError(f"Rule id {r['id']} reused for another target")
            groups.setdefault(key,[]).append((layer,r))
    rules=[]; effective=[]; conflicts=[]
    for key, sources in groups.items():
        first=sources[0][1]
        records=[{"source_id":layer["id"],"source":layer["title"],"clause":r["clause"],
                  "rule_id":r["id"],"value":show_constraint(r),"fixable":r["fixable"]} for layer,r in sources]
        same=all(constraint(first)==constraint(r) for _,r in sources)
        safe=same and all(r["fixable"] for _,r in sources)
        status="conflict" if not same else "merged" if len(sources)>1 else "active"
        entry={"key":key,"rule_id":first["id"],"title":first["title"],"category":first["category"],
               "status":status,"fixable":safe,"sources":records,"clause":first["clause"]}
        effective.append(entry)
        if not same:
            conflicts.append({**entry,"reason":"Источники задают разные ограничения для одной области. Нужен согласованный пункт; приоритет автоматически не выбирается."})
            continue
        merged=deepcopy(first)
        merged["fixable"]=safe
        merged["sources"]=records
        if any(r["severity"]=="error" for _,r in sources):
            merged["severity"]="error"
        rules.append(merged)
    digest_source={"schema":SCHEMA_VERSION,"scenario":scenario,"rules":rules,"effective":effective}
    if scenario == "custom":
        digest_source["profile"] = [{"id": layer["id"], "version": layer["version"], "title": title, "description": description} for layer in layers]
    digest=hashlib.sha256(json.dumps(digest_source,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    return {"scenario":scenario,"title":title,"description":description,"ruleset_id":digest,
            "source_count":len(layers),"merged_count":sum(e["status"]=="merged" for e in effective),
            "effective_count":len(rules),"entries":effective,"conflicts":conflicts,"rules":rules}


def public_resolution(resolved):
    return {k:v for k,v in resolved.items() if k!="rules"}
