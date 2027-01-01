# Indoor photos: rooms, venues, vehicle interiors

Read this when the photo was taken inside a building or vehicle. It replaces steps 2 to 5 of `SKILL.md`; the privacy rules, hard rules, output
format and confidence tiers there still apply. Adapted from indoor-geolocator (MIT, see `licenses/indoor-geolocator.txt`).

| File | Read when |
|---|---|
| `indoor-clues.md` | step 1: what sockets, fittings, signs, prices and products say about the country or town |
| `indoor-scenes.md` | step 2: where to look for a hotel, home, restaurant, shop, station, museum, school or car, and listing sites by country |

**The usual mistake is naming a look-alike.** Hotels, chains and cafés share furniture, carpets and layouts, and image search returns similar
rooms with a venue name attached. A venue is an answer only when the photo names it, or when its own photos agree on fixed features
and its closest rival's photos don't.

## People and private homes

- Never identify a person, use face search, or look through a poster's other posts. Use uniforms and badges only for what they say about the place.
- Hard rule 0 covers private homes: ask once what the search is for. Without a legitimate purpose, stop at town level. Public venues and property listings are fine.
- Leave private names and house numbers out of the report. Prefer crops without people when the user agrees to an upload.

## 1. Read the photo

```bash
uv run ${CLAUDE_SKILL_DIR}/scripts/intake.py photo.jpg --out-dir intake/          # metadata, crops, OCR, QR codes and barcodes; local only
uv run ${CLAUDE_SKILL_DIR}/scripts/board.py init --photo photo.jpg --scene indoor
```

Before reading the tool output, write 2 to 4 hypotheses with the reason for each and what would separate them (`board.py clue … --kind hypothesis --status inferred`).
Then open every crop and go through `indoor-clues.md`. Read text yourself: OCR often finds nothing in a room, and sometimes reads patterns as letters.

- Fixed things outrank portable things. A socket in the wall is evidence about the building. A pen, mug, book or travel adapter is evidence about the object.
- Clues with one origin count once. Give them the same group: `board.py clue "…" --group menu`. Five items of décor are one observation.

## 2. Narrow the region, then list the venues

Names come first. For a venue name, phone number or web address in the photo: `poi.py "<name>" --city <city>`, and your own web search with the text in quotes.
Add every venue with that name to the board, and check whether the object that carries the name is portable.

Without a name, intersect fixed standards. One standard never settles a country:

```bash
uv run ${CLAUDE_SKILL_DIR}/scripts/clues.py lookup sockets                                          # describe the socket, then match its shape
uv run ${CLAUDE_SKILL_DIR}/scripts/board.py apply --kind standards --value "plug=G currency=£ drive=left" --file socket.png
```

When the town or district is likely, list every venue of that kind there and put them all on the board:

```bash
uv run ${CLAUDE_SKILL_DIR}/scripts/osm.py find --bbox <s,w,n,e> '["tourism"="hotel"]' --out venues.json      # or ["amenity"="restaurant"], ["tourism"="museum"] …
uv run ${CLAUDE_SKILL_DIR}/scripts/board.py add --from venues.json --level point --parent <town>
```

A brand is a category, not an answer. The branch needs a feature that only that branch has.

## 3. Get photos of the candidates

```bash
uv run ${CLAUDE_SKILL_DIR}/scripts/refs.py "<venue> <town>" --out-dir refs_A/        # open photo collections: good for museums, stations, known venues
uv run ${CLAUDE_SKILL_DIR}/scripts/match.py rank --query photo.jpg --images refs_A/pictures --method patch --out A.json --sheet A.jpg
```

- The collections hold few photos of ordinary hotels, flats and shops. For those, use your own web search or browser tool: the venue's own gallery,
  booking and review sites (`indoor-scenes.md`, last section). Save the pictures in one folder per candidate and rank the folder the same way.
  Don't open Chinese or Russian sites.
- Search by area too: `refs.py "<kind of venue> <town>"`. The pictures most similar to the photo come first, with their titles.
- A reverse image search often finds a booking or review page. It needs the user's agreement for this photo (`search.md` section 1).
- `--query-box x0,y0,x1,y1` compares one part, such as the ceiling or the window wall. Use it when the rest is furniture.
- Rooms on opposite sides of a corridor are often mirror images: also rank a flipped copy (`imgprep.py variants`).
- A high rank puts a picture first in the sheet. It proves nothing. A low score or 0 inliers doesn't exclude a venue: a renovation, another angle or another year has the same effect.

Record each search, including those that did not run: `board.py searched "hotel gallery photos" --for "<venue>" --status results --file A.json`.

## 4. Compare, and compare the rival the same way

1. **Before looking**, write what would rule the candidate out: `board.py falsify "<venue>" --text "give up if the windows are rectangular in every room type"`.
2. List the fixed features of the user's photo first. Then check each reference against the list.

| Counts | Doesn't count alone |
|---|---|
| Window and door number, shape, glazing bars, position | Furniture, bedding, curtains, lamps |
| Ceiling shape, beams, panels, columns, stairs | Wall colour, wallpaper |
| Built-in counters, fireplaces, panelling, bathroom layout | Prints and ornaments any venue can buy |
| Stone or tile floor patterns; carpet made for the venue | Rugs, standard carpet |
| Positions of sockets, radiators, vents | Seasonal decoration, menus |
| The view; art made for the venue | A chain's standard furnishing |

3. Record the result honestly:
   - Three or more fixed features agree and none disagrees: `board.py clue "…" --kind match --status matched --file A.jpg --features "arched window pair; 3x4 panelled ceiling; green marble fireplace"`, then `evidence --for "<venue>":30`.
   - One or two agree: `--status observed`. Only the style agrees: nothing is confirmed.
   - A fixed feature disagrees: check other rooms, floors and the mirror image, then `evidence --against`.
   - The same photograph on the venue's page is a lead, not a match, because it can't confirm itself. Look for a different photo of the room. If the picture is on pages of several venues, it is a stock or brand picture.
4. **Run sections 3 and 4 for the closest rival.** If the rival shows the same features, they are a shared design. Record the match for the area or group
   that contains both, and look for what only one has: the view, the room shape, local art. `board.py check` fails a match that fits two venues and warns when no rival was compared.

## 5. Windows, sunlight and reflections

- A window view is an outdoor photo. Crop it and use the outdoor tools: signs, skyline, driving side, then `osm.py`, `gsv.py`, `geo.py intersect`.
  With four or more known points in the view, `pose.py solve` gives position, direction and height.
- Text on glass reads mirrored from inside. At night the glass reflects the room.
- **Floor:** with a level camera, the horizon line crosses everything at camera height. Count the floors of the building opposite below that line. Homes have about 2.8 to 3.2 m per floor, offices and hotels 3.5 to 4.2 m.
- **Sunlight:** direct sun through a window means the sun is within 90° of the direction the window faces. Check it with `sun.py` and the map. A patch of light lies on the side away from the sun; tan(elevation) = window edge height ÷ distance along the light.
- **Landmarks:** `geo.py bearing <candidate> <landmark>` must fall inside the window's view. For a prayer direction sign, use 21.4225,39.8262.
- Mirrors, screens and polished surfaces can show what is behind the camera. Don't use reflections in eyes or glasses to identify anyone.

## 6. Finish

- Check the answer against facts that did not produce it: time zone against the EXIF offset, season, sockets and language, whether the venue existed then.
- Use the building's coordinates, not the street or town centre, with a radius that covers the building. Name the room only with a room number, or a view match plus the floor.
- If no venue is confirmed, the answer is the finest level that is (often the town), and the best venue goes in separately as an unverified lead with the test that would settle it.
- Run `board.py check` and `report` as in `SKILL.md` step 6. The evidence image needs a satellite map of the building plus the photo comparison as panels.
- Building level is high only with two independent lines of evidence: the name in the photo plus a match, or a match plus the view. A match with no rival compared is medium at most.
