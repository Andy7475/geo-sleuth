# Searching for places in mainland China

Region-specific half of `references/search.md`. The general method (variants, vote counting, after a hit) stays there.

This edition doesn't use services run from China, so coverage here is thinner than in the original project: no Chinese image search, no street view on the mainland, no Chinese map search. Say so in the conclusion when it limits the result.

What still works:

- **Lookup tables**: plates, area codes and administrative divisions are bundled files; `clues.py lookup` sends nothing.
- **Keyword search in Chinese**: `uv run scripts/revimg.py --query "<city> 出租车 颜色" --out-dir q/` (query: <city> taxi color) on Mojeek, Qwant and Bing. If a result is hosted in China, use its title and don't open it.
- **Place names**: `poi.py "<name>" --region cn --sources osm,photon`. Residential compounds and shops are often missing from OpenStreetMap; an empty result proves nothing.
- **Photos**: Wikimedia Commons, Getty and Alamy captions, Tripadvisor.
- **Confirmation**: satellite imagery, `terrain.py` ridgelines and `osm.py` geometry instead of street view.
