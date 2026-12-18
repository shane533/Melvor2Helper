#!/usr/bin/env python3
"""Build Astrology constellation/node reference data for Melvor2Helper."""
import re


def _short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


def _has_lp(blob, s):
    s = s.encode() if isinstance(s, str) else s
    return len(s) < 128 and bytes([len(s)]) + s in blob


def _clean(s):
    if not s:
        return ""
    s = str(s).replace("\\n", " ").replace("\n", " ")
    s = re.sub(r"\[br\]", " ", s, flags=re.I)
    s = re.sub(r"\[/?[^\]]+\]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _fmt_value(val, token):
    try:
        v = float(val)
    except Exception:
        return str(val)
    if token.startswith("cond:"):
        return "+" if v >= 0 else ""
    if "%" in token:
        dec = 2 if "0.##" in token else 0
        return ("%+.*f%%" % (dec, v * 100))
    if "intervaltime" in token:
        if abs(v) >= 10:
            return ("%+g" % (v / 1000.0)) + "s"
        return "%+g" % v
    if "0.##" in token:
        return "%+g" % round(v, 2)
    return "%+d" % int(round(v))


def build_astrology_data(b, raw, objs, items):
    nodes = {o["Id"]: o for o in objs.get("AstrologyNode", [])}
    constellations = objs.get("AstrologyConstellation", [])

    # 所有对象的显示名（Recipe/Category/Effect 等）
    name_by_id = {}
    for arr in objs.values():
        if not isinstance(arr, list):
            continue
        for o in arr:
            if not isinstance(o, dict):
                continue
            oid = _short(o.get("Id"))
            dn = o.get("DisplayName")
            if isinstance(dn, dict):
                dn = dn.get("Singular") or dn.get("Plural")
            if oid and isinstance(dn, str) and dn:
                name_by_id.setdefault(oid, dn)

    templates = {}
    for d in raw.get("ComponentModifierDescriptions", []):
        key = d.get("Key") or {}
        st = key.get("Stat") or {}
        k = (_short(st.get("StatsType")), st.get("Name"))
        templates.setdefault(k, []).append(d)

    def ctx_display(ctx, path):
        # path like Component.Entity.DisplayName / Recipe.DisplayName / Category.DisplayName
        parts = path.split(".")
        cur = ctx
        for p in parts:
            if p == "DisplayName":
                if isinstance(cur, str):
                    if cur.startswith("MelvorBase:"):
                        return name_by_id.get(_short(cur), _short(cur))
                    return cur
                if isinstance(cur, dict):
                    dn = cur.get("DisplayName")
                    if isinstance(dn, dict):
                        return dn.get("Singular") or dn.get("Plural") or "?"
                    return dn or "?"
                return "?"
            if not isinstance(cur, dict) or p not in cur:
                return "?"
            cur = cur.get(p)
        return str(cur)

    def render_template(tpl, val, ctx):
        s = tpl
        s = re.sub(r"\{Value:cond:[^}]+\}", lambda m: _fmt_value(val, "cond:"), s)
        s = re.sub(r"\{Value:([^}]+)\}",
                   lambda m: _fmt_value(val, m.group(1)), s)
        s = re.sub(r"\{LocalContext\.([^}]+)\}",
                   lambda m: str(ctx_display(ctx, m.group(1))), s)
        return re.sub(r"\s+", " ", s).strip()

    def bonus_text(entry):
        st = entry.get("Stat") or {}
        sname = st.get("Name") or "?"
        stype = _short(st.get("StatsType"))
        val = entry.get("Value", 0)
        ctx = entry.get("LocalContext") or {}
        cands = []
        for d in templates.get((stype, sname), []):
            key = d.get("Key") or {}
            comb = key.get("LocalContextObjectCombination") or []
            if all(k in ctx and ctx[k] is not None for k in comb):
                cands.append(d)
        if cands:
            cands.sort(key=lambda d: -len((d.get("Key") or {}).get("LocalContextObjectCombination") or []))
            try:
                txt = render_template(cands[0].get("TemplateString") or "", val, ctx)
                if txt:
                    return txt
            except Exception:
                pass
        # 回退：仍给出可读的 Stat + 上下文
        ent = _short(((ctx.get("Component") or {}).get("Entity")))
        suffix = (" (" + ent + ")") if ent else ""
        return "%s %s%s" % (sname, _fmt_value(val, "+0.##"), suffix)

    def node_bonus_texts(node):
        out = []
        bonuses = node.get("Bonuses") or {}
        for key in ("Global", "Component"):
            for entry in bonuses.get(key) or []:
                t = bonus_text(entry)
                if t and t not in out:
                    out.append(t)
        for eff in bonuses.get("CombatEffect") or []:
            if isinstance(eff, dict):
                mod = eff.get("Modifier") if isinstance(eff.get("Modifier"), dict) else {}
                eo = mod.get("Effect")
                typ = _short(eo.get("Type")) if isinstance(eo, dict) else (_short(eo) if eo else None)
                if typ:
                    t = "Combat effect: " + typ
                    if t not in out:
                        out.append(t)
        return out

    def req_texts(reqs):
        out = []
        for q in reqs or []:
            typ = _short(q.get("Type"))
            d = q.get("Data") or {}
            if typ == "Level":
                ent = _short((d.get("Component") or {}).get("Entity"))
                out.append("%s Lv %s" % (ent, d.get("Level")))
            else:
                out.append(typ)
        return out

    def node_obj(nid):
        n = nodes.get(nid) or {}
        return {
            "id": nid,
            "name": n.get("DisplayName") or nid,
            "type": n.get("NodeType") or "Minor",
            "unlocked": _has_lp(b, "MelvorBase:" + nid),
            "description": _clean(n.get("Description") or ""),
            "bonuses": node_bonus_texts(n),
            "requirements": req_texts(n.get("UnlockRequirements") or []),
        }

    out = []
    for c in constellations:
        cid = c["Id"]
        major = [node_obj(_short(x)) for x in (c.get("MajorNodes") or [])]
        minor = [node_obj(_short(x)) for x in (c.get("MinorNodes") or [])]
        out.append({
            "id": cid,
            "name": c.get("DisplayName") or cid,
            "requirements": req_texts(c.get("Requirements") or []) + req_texts(c.get("SecondaryRequirements") or []),
            "major": major,
            "minor": minor,
            "unlocked": sum(1 for n in major + minor if n["unlocked"]),
            "total": len(major) + len(minor),
        })
    return {
        "constellations": out,
        "total_nodes": sum(c["total"] for c in out),
        "unlocked_nodes": sum(c["unlocked"] for c in out),
        "minor_nodes": sum(len(c["minor"]) for c in out),
        "major_nodes": sum(len(c["major"]) for c in out),
    }
