"""Extraction de la symbologie publique d'un portail ArcGIS (Enterprise ou Online).

Usage interne (Phase 1 - benchmark) : récupère, pour les items publics d'une
organisation, la configuration JSON (Web Map, Dashboard, StoryMap, Experience,
application web), les miniatures, puis aplatit les renderers des couches en un
tableau de symboles (couleurs RGBA converties en HEX).

Les fichiers produits vont dans references/ (non versionné) : ils servent de
référence de style interne, jamais de contenu publié.

Exemple :
    python -I scripts/00_references/extraire_symbologie_arcgis.py \
        --portal https://sigterritorial.est-ensemble.fr/portal \
        --items references/est_ensemble/json/items_publics.json \
        --out references/est_ensemble/json
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

TYPES_CONFIG = {"Web Map", "Dashboard", "StoryMap", "Web Experience", "Web Mapping Application"}
OWNERS_EXCLUS = {"esri_apps", "esri", "esri_en"}


def get_json(url: str, retries: int = 2) -> dict | None:
    url = urllib.parse.quote(url, safe=":/?&=%#,")  # noms de services accentués (Déchets…)
    for k in range(retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception as exc:  # réseau, JSON invalide, 403…
            if k == retries:
                print(f"  ! {url} -> {exc}")
                return None
            time.sleep(1.5)
    return None


def slug(txt: str) -> str:
    txt = re.sub(r"[^\w\-]+", "_", txt, flags=re.UNICODE).strip("_")
    return txt[:60]


def rgba_hex(c) -> tuple[str, float] | None:
    if isinstance(c, list) and len(c) >= 3 and all(isinstance(v, (int, float)) for v in c[:3]):
        a = c[3] if len(c) > 3 else 255
        return "#{:02X}{:02X}{:02X}".format(*[int(v) for v in c[:3]]), round(a / 255, 2)
    return None


def symbol_rows(sym: dict | None) -> dict:
    """Résume un symbole Esri (esriSFS/SLS/SMS/PMS/CIM) en couleur de remplissage/contour."""
    out = {"symbol_type": "", "fill_hex": "", "fill_alpha": "", "outline_hex": "", "outline_width": "", "size": ""}
    if not sym:
        return out
    out["symbol_type"] = sym.get("type", "")
    fill = rgba_hex(sym.get("color"))
    if fill:
        out["fill_hex"], out["fill_alpha"] = fill
    ol = sym.get("outline") or {}
    oc = rgba_hex(ol.get("color"))
    if oc:
        out["outline_hex"] = oc[0]
        out["outline_width"] = ol.get("width", "")
    if sym.get("type") == "esriSLS":
        out["outline_width"] = sym.get("width", "")
    out["size"] = sym.get("size", "")
    if sym.get("type") == "CIMSymbolReference":  # symbole CIM : on prend la 1re couleur trouvée
        cols = re.findall(r'"values":\s*\[([\d\.\s,]+)\]', json.dumps(sym))
        if cols:
            vals = [float(v) for v in cols[0].split(",")[:3]]
            out["fill_hex"] = "#{:02X}{:02X}{:02X}".format(*[int(v) for v in vals])
    return out


def renderer_rows(renderer: dict | None) -> list[dict]:
    rows = []
    if not renderer:
        return rows
    rtype = renderer.get("type", "")
    field = renderer.get("field1") or renderer.get("field") or ""
    if rtype == "simple":
        rows.append({"renderer": rtype, "field": "", "value": "", "label": renderer.get("label", ""), **symbol_rows(renderer.get("symbol"))})
    elif rtype == "uniqueValue":
        for u in renderer.get("uniqueValueInfos", []):
            rows.append({"renderer": rtype, "field": field, "value": u.get("value", ""), "label": u.get("label", ""), **symbol_rows(u.get("symbol"))})
        if renderer.get("defaultSymbol"):
            rows.append({"renderer": rtype, "field": field, "value": "<défaut>", "label": renderer.get("defaultLabel", ""), **symbol_rows(renderer.get("defaultSymbol"))})
    elif rtype == "classBreaks":
        for b in renderer.get("classBreakInfos", []):
            rows.append({"renderer": rtype, "field": field, "value": f"≤ {b.get('classMaxValue')}", "label": b.get("label", ""), **symbol_rows(b.get("symbol"))})
    else:
        rows.append({"renderer": rtype, "field": field, "value": "", "label": "", **symbol_rows(renderer.get("symbol"))})
    return rows


def layer_service_json(url: str, cache: dict) -> list[tuple[str, dict]]:
    """Renvoie [(nom_couche, json_couche)] pour une URL de service ou de couche."""
    if url in cache:
        return cache[url]
    res = []
    if re.search(r"/(MapServer|FeatureServer)/\d+$", url):
        d = get_json(url + "?f=json")
        if d:
            res.append((d.get("name", ""), d))
    elif re.search(r"/(MapServer|FeatureServer)$", url):
        d = get_json(url + "/layers?f=json")
        for lyr in (d or {}).get("layers", []):
            res.append((lyr.get("name", ""), lyr))
    cache[url] = res
    return res


def walk_webmap_layers(layers: list, parent: str = ""):
    for lyr in layers or []:
        title = (parent + " / " if parent else "") + str(lyr.get("title") or lyr.get("id") or "")
        yield title, lyr
        if lyr.get("layers"):
            yield from walk_webmap_layers(lyr["layers"], title)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--portal", required=True)
    ap.add_argument("--items", required=True, help="JSON issu de la recherche des items publics")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-thumbs", action="store_true")
    args = ap.parse_args()

    rest = args.portal.rstrip("/") + "/sharing/rest"
    out = Path(args.out)
    items = json.loads(Path(args.items).read_text(encoding="utf-8"))
    sel = [i for i in items if i["type"] in TYPES_CONFIG and i["owner"] not in OWNERS_EXCLUS]
    print(f"{len(sel)} items à configurer")

    (out / "thumbnails").mkdir(parents=True, exist_ok=True)
    sym_rows, cache = [], {}
    for it in sel:
        tdir = out / "items" / slug(it["type"])
        tdir.mkdir(parents=True, exist_ok=True)
        fname = tdir / f"{it['id']}_{slug(it['title'])}.json"
        data = get_json(f"{rest}/content/items/{it['id']}/data?f=json")
        if data is None:
            continue
        fname.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        if it.get("thumbnail") and not args.no_thumbs:
            ext = Path(it["thumbnail"]).suffix or ".png"
            try:
                urllib.request.urlretrieve(f"{rest}/content/items/{it['id']}/info/{urllib.parse.quote(it['thumbnail'])}",
                                           out / "thumbnails" / f"{it['id']}{ext}")
            except Exception as exc:
                print("  ! miniature", it["id"], exc)

        if it["type"] != "Web Map":
            continue
        base = data.get("baseMap", {})
        for bl in base.get("baseMapLayers", []):
            sym_rows.append({"webmap_id": it["id"], "webmap": it["title"], "layer": "FOND: " + (bl.get("title") or bl.get("id", "")),
                             "source": bl.get("url") or bl.get("styleUrl") or bl.get("itemId", ""), "origine": "fond de plan",
                             "renderer": bl.get("layerType", ""), "field": "", "value": "", "label": base.get("title", ""),
                             "symbol_type": "", "fill_hex": "", "fill_alpha": bl.get("opacity", ""), "outline_hex": "", "outline_width": "", "size": ""})
        for title, lyr in walk_webmap_layers(data.get("operationalLayers", [])):
            url = lyr.get("url", "")
            ld = lyr.get("layerDefinition") or {}
            renderer = (ld.get("drawingInfo") or {}).get("renderer")
            popup = "oui" if lyr.get("popupInfo") else ""
            if renderer:
                for r in renderer_rows(renderer):
                    sym_rows.append({"webmap_id": it["id"], "webmap": it["title"], "layer": title, "source": url, "origine": "web map" + (" +popup" if popup else ""), **r})
            elif url:
                for lname, lj in layer_service_json(url, cache):
                    rr = renderer_rows((lj.get("drawingInfo") or {}).get("renderer"))
                    for r in rr:
                        sym_rows.append({"webmap_id": it["id"], "webmap": it["title"], "layer": f"{title} > {lname}", "source": url, "origine": "service" + (" +popup" if popup else ""), **r})

    cols = ["webmap_id", "webmap", "layer", "source", "origine", "renderer", "field", "value", "label",
            "symbol_type", "fill_hex", "fill_alpha", "outline_hex", "outline_width", "size"]
    with open(out / "symbologie_webmaps.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter=";")
        w.writeheader()
        w.writerows(sym_rows)
    print(f"{len(sym_rows)} lignes de symbologie -> {out / 'symbologie_webmaps.csv'}")


if __name__ == "__main__":
    main()
