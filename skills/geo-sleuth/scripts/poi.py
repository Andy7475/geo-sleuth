#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Place name, estate or development name, shop name → coordinate candidates (no API key).

Reverse image search often returns "the photo may be XX Gardens" or "XX Tower"; a name read on a web page must be placed at coordinates before it can be checked.
The same name often exists many times in one country; the script lists every same-name point, and other clues in the photo pick among them.

Sources (both search OpenStreetMap data, coordinates WGS84):
  osm     Nominatim, run by the OpenStreetMap Foundation (UK)
  photon  Photon, run by komoot (Germany): more tolerant of spelling and partial names

Examples:
  poi.py "<development name>" --city <city> --region gb   # restricted to one country (region pack code or ISO code)
  poi.py "<name>" --sources osm,photon                    # ask both
  poi.py "<street address or place name>" --region mx
  poi.py "<hotel name>" --city <city> --out pois.json && tiles.py sheet --points pois.json --zoom 18 --out pois_sheet.jpg
"""
from __future__ import annotations

import argparse
from _net import curl_args, PROXY_HELP, check_url
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import geo  # noqa: E402
import regions  # noqa: E402

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


def _curl(url: str, proxy: str | None = None, ua: str = UA, timeout: int = 25) -> str:
    cmd = ["curl", "-q", "-sS", "-m", str(timeout), "-A", ua, check_url(url)]
    cmd += curl_args(proxy)
    # Pages are UTF-8. Without encoding=, Chinese Windows decodes as GBK, and stdout is None when decoding fails
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(f"Request failed (curl exit code {r.returncode}): {r.stderr.strip()[:200]}", file=sys.stderr)
    return r.stdout


def search_osm(kw: str, city: str | None, n: int, proxy: str | None, country: str) -> list[dict]:
    q = {"q": f"{kw} {city}" if city else kw, "format": "jsonv2", "limit": n, "accept-language": "en"}
    if country:
        q["countrycodes"] = country
    raw = _curl("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(q), proxy=proxy,
                ua="geo-sleuth/1.0 (photo geolocation research)")
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        print(f"Nominatim did not return JSON (check service availability with doctor.py --network): {raw[:120]}", file=sys.stderr)
        return []
    return [{"src": "osm", "name": p.get("name") or p.get("display_name", "").split(",")[0],
             "city": "", "area": "", "address": p.get("display_name", ""), "type": f"{p.get('category')}/{p.get('type')}",
             "wgs": [round(float(p["lat"]), 6), round(float(p["lon"]), 6)]} for p in d]


def search_photon(kw: str, city: str | None, n: int, proxy: str | None, country: str) -> list[dict]:
    q = {"q": f"{kw} {city}" if city else kw, "limit": n * 3 if country else n, "lang": "en"}    # the country is filtered here, so ask for more
    raw = _curl("https://photon.komoot.io/api/?" + urllib.parse.urlencode(q), proxy=proxy, ua="geo-sleuth/1.0 (photo geolocation research)")
    try:
        feats = json.loads(raw).get("features") or []
    except (json.JSONDecodeError, AttributeError):
        print(f"Photon did not return JSON (check service availability with doctor.py --network): {raw[:120]}", file=sys.stderr)
        return []
    rows = []
    for f in feats:
        p = f.get("properties") or {}
        if country and (p.get("countrycode") or "").lower() != country.lower():
            continue
        lon, lat = f["geometry"]["coordinates"][:2]
        addr = ", ".join(x for x in (p.get("street"), p.get("city"), p.get("county"), p.get("state"), p.get("country")) if x)
        rows.append({"src": "photon", "name": p.get("name") or p.get("street") or "", "city": p.get("city", ""), "area": "", "address": addr,
                     "type": f"{p.get('osm_key')}/{p.get('osm_value')}", "wgs": [round(float(lat), 6), round(float(lon), 6)]})
    return rows[:n]


def _neg_coords(argv: list[str]) -> list[str]:
    """argparse treats negative coordinates like -1.45,-48.5 as option names; a leading space makes them plain values (float ignores the space). Every southern- or western-hemisphere case needs this."""
    return [" " + a if re.match(r"^-\d[\d.]*(,-?[\d.]+)+$", a) else a for a in argv]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("keyword", help="place name, residential compound name, housing development name, or shop name")
    ap.add_argument("--city", help="city name, (omit to search the whole country)")
    ap.add_argument("--region", help="region pack (code or name): sources and Nominatim country come from its services.poi")
    ap.add_argument("--sources", help="any of osm,photon, comma-separated (default: the region pack's; without --region, the sources of a pack whose services.poi.keyword_scripts match the keyword, else osm)")
    ap.add_argument("--limit", type=int, default=10, help="max results per source")
    ap.add_argument("--country", help="Nominatim country code (default: the region pack's; without one, no restriction)")
    ap.add_argument("--proxy", default=os.environ.get("GEO_PROXY"), help=PROXY_HELP)
    ap.add_argument("--out", type=Path, help="write {name: [lat, lon]} (WGS84) for tiles.py mark / sheet")
    args = ap.parse_args(_neg_coords(sys.argv[1:]))
    svc = {}
    if args.region:
        pk = regions.resolve(args.region)
        if pk:
            svc = (pk.get("services") or {}).get("poi") or {"sources": "osm", "country": pk["code"].lower()}
        elif re.fullmatch(r"[A-Za-z]{2}", args.region.strip()):
            # No pack for this country: still restrict Nominatim to it rather than searching the whole world
            svc = {"sources": "osm", "country": args.region.strip().lower()}
            print(f"No region pack for '{args.region}': OSM only, restricted to countrycodes={svc['country']}", file=sys.stderr)
        else:
            sys.exit(f"No region pack for '{args.region}' (installed: {', '.join(sorted(regions.packs()))}): "
                     f"pass its ISO 3166-1 alpha-2 code (e.g. --region in) so the search stays inside that country")
    by_script = None if args.region else regions.poi_for_script(args.keyword)   # sources only: no country restriction without --region
    args.sources = args.sources or svc.get("sources") or (by_script or {}).get("sources") or "osm"
    args.country = args.country if args.country is not None else svc.get("country", "")

    src = {x.strip() for x in args.sources.split(",") if x.strip()}
    if not src or src - {"osm", "photon"}:
        ap.error(f"unknown source in '{args.sources}': choose from osm, photon")
    rows: list[dict] = []
    if "osm" in src:
        rows += search_osm(args.keyword, args.city, args.limit, args.proxy, args.country)
    if "photon" in src:
        rows += search_photon(args.keyword, args.city, args.limit, args.proxy, args.country)

    # Deduplicate when two sources return the same place (within 150 m and one name contains the other)
    uniq: list[dict] = []
    for r in rows:
        if any(geo.distance(r["wgs"], u["wgs"]) < 150 and (r["name"] in u["name"] or u["name"] in r["name"]) for u in uniq):
            continue
        uniq.append(r)
    print(f"\n{len(uniq)} candidates with coordinates (WGS84):")
    pts = {}
    for i, r in enumerate(uniq, 1):
        label = f"{i:02d} {r['name']} {r['area']}".strip()
        pts[label] = r["wgs"]
        print(f"  {label}  {r['wgs'][0]},{r['wgs'][1]}  [{r['src']}] {r['type']}  {r['address'][:60]}")
    if not uniq:
        print("  None. Try another spelling (drop a generic suffix, add the district name), or use revimg.py --query to search the web for an address")
    if args.out:
        args.out.write_text(json.dumps(pts, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"-> {args.out}")
    if len(uniq) >= 2:
        # Several campuses of one school or several branches of a chain all show up here; the first one is not necessarily the right one
        print(f"\nAll {len(uniq)} places must be candidates; don't take only the first one: "
              + (f"`board.py add --from {args.out} --level area --parent <parent>` puts them all on the candidate board" if args.out
                 else "add --out pois.json, then `board.py add --from pois.json --level area` puts them all on the candidate board"))


if __name__ == "__main__":
    # Chinese Windows outputs GBK by default: it crashes on m² or ñ, and the Chinese the agent reads is garbled
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    main()
