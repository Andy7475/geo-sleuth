# How geo-sleuth works

geo-sleuth is not a standalone application. It is a **skill**: a set of written instructions plus Python scripts. An AI agent such as Claude Code reads the instructions, runs the scripts and decides what to do next. For how to generalise this design, see [GENERAL-ARCHITECTURE.md](GENERAL-ARCHITECTURE.md).

## 1. Overview

```mermaid
flowchart TB
  U["User: photo and question"] --> H["Agent harness<br/>(Claude Code, Codex, Cursor...)"]
  H <--> M["Language model<br/>(hosted by the model provider)"]
  S["SKILL.md<br/>rules and workflow"] --> H
  R["references/ and regions/<br/>read only when needed"] --> H
  H -->|shell commands| T["scripts/*.py<br/>run with uv"]
  T <--> F["Local files<br/>board.json, intake/, images, .geo-cache/"]
  T --> N["_net.py and config/network.json<br/>block and allow lists"]
  N --> X["Map, imagery and search services"]
  F -->|text output and contact sheets| H
```

| Layer | Does | Where |
|---|---|---|
| Judgement | Reads the photo, proposes ideas, chooses the next script, compares the top few results | The model, guided by `SKILL.md` |
| Perception | Reads text, scores and ranks images | `intake.py`, `ocr.py`, `sat_scan.py`, `match.py` |
| Calculation | Sun position, camera geometry, terrain, map queries | `sun.py`, `geo.py`, `pose.py`, `terrain.py`, `osm.py` |
| Record and rules | Stores candidates and evidence, ranks them, refuses weak exclusions | `board.py` |

## 2. What goes into the prompt

```mermaid
flowchart TB
  A["Loaded at the start<br/>- harness system prompt and tool definitions<br/>- user's CLAUDE.md<br/>- SKILL.md, about 30 KB<br/>- the photo and the question"]
  P["Model context"]
  Q["Next command, or the answer"]
  E["Added while working<br/>- script output<br/>- reference files, read one at a time (about 160 KB in total)<br/>- contact sheets of top-ranked images"]
  A --> P --> Q --> E
  E --> P
```

- **Before the skill is used**, the harness typically shows the model only its name and description. The full `SKILL.md` loads when the skill is invoked.
- **The scripts are not in the prompt.** The model sees their commands and output, and their source only if it opens the files.
- **The context keeps growing.** One observed run started at about 54,000 input tokens, including the harness, and used about 2.4 million in total over 24 model calls. About 95% of those were cached re-reads.
- **Bulk data stays out.** In that run the scripts scored about 1,100 street images. The model saw four contact sheets of the 16 best from each batch.

## 3. The workflow

```mermaid
sequenceDiagram
  actor U as User
  participant A as Agent and model
  participant I as intake.py
  participant B as board.py
  participant S as Search and geometry scripts
  participant E as evidence.py
  U->>A: Photo
  A->>I: Extract metadata, crops and text (local)
  I-->>A: intake.md
  A->>B: Add clues and candidate places
  loop Until one candidate stands out
    A->>B: next
    B-->>A: Suggested test
    A->>S: Test or scan the candidates
    S-->>A: Ranked results and files
    A->>B: Evidence for and against
  end
  A->>S: Confirm with street view and geometry
  A->>E: Draw the evidence image
  A->>B: check, then report
  B-->>A: Pass or fail, and result.json
  A-->>U: Place, error radius, confidence, evidence
```

The agent can skip or reorder steps, because the order is an instruction and not enforced code.

## 4. The scripts

```mermaid
flowchart TB
  P["Read the photo<br/>intake.py runs exif.py, imgprep.py, ocr.py, codes.py<br/>and revimg.py only with --allow-upload"]
  C["List candidates<br/>clues.py, regions.py, gazetteer.py, osm.py, poi.py"]
  R["Search and rank<br/>sat_scan.py, tiles.py, gsv.py, refs.py, match.py"]
  K["Calculate<br/>sun.py, geo.py, pose.py, terrain.py"]
  B["Record and check<br/>board.py"]
  E["Draw the evidence<br/>evidence.py"]
  P --> C
  C --> R
  C --> K
  R --> B
  K --> B
  B -->|not settled| C
  B -->|settled| E
```

| Script | Purpose | Uses the network |
|---|---|---|
| `intake.py` | Runs the metadata, crop and text steps in parallel | Only with `--allow-upload` |
| `exif.py`, `imgprep.py`, `ocr.py`, `codes.py` | Metadata, crops, text recognition, QR codes and barcodes | No |
| `revimg.py` | Reverse image search and keyword search | Bing, Mojeek, Qwant; Google Cloud Vision if chosen |
| `refs.py` | Reference photos of venues and places | Wikimedia Commons, Openverse |
| `clues.py`, `standards.py`, `regions.py` | Lookup tables, country standards and country packs | No |
| `gazetteer.py`, `osm.py` | Administrative areas and map features | Overpass |
| `poi.py` | Place name to coordinates | Nominatim, Photon |
| `tiles.py`, `sat_scan.py` | Satellite images, ranked with CLIP | Google or Esri, Hugging Face |
| `gsv.py` | Finds and renders street view | Google |
| `match.py` | Ranks images with DINOv2 (whole image, or patches for rooms), then SIFT | Hugging Face, and Google when rendering |
| `sun.py`, `geo.py`, `pose.py` | Sun, bearings, camera position | No |
| `terrain.py` | Skylines from elevation data | Amazon S3 |
| `board.py` | Candidates, evidence, ranking, checks | Through `gazetteer.py` |
| `evidence.py` | Final evidence image | No |
| `doctor.py`, `refresh.py` | Setup check; updating lookup tables | Optional; yes |

Shared helpers: `_net.py` (checks every request against `config/network.json`), `_image.py` (safe image reading and cleaning untrusted text), `_browser.py` (restricted browser), `_device.py` (GPU or CPU), `_font.py`.

`board.py` also runs `gazetteer.py` and `clues.py` itself, to add candidates automatically.

## 5. How the board makes decisions

`board.json` is the working record. Each candidate starts equal, and each piece of evidence multiplies its score by a likelihood ratio.

| Clue status | Largest effect on a score | Can exclude a candidate? |
|---|---|---|
| Inferred | 3 times | No |
| Observed | 5 times | No |
| Matched (3 or more fixed features agree in a reference photo) | 50 times | No |
| Read (text) | 50 times | Yes, with a computed file |
| Computed | 50 times | Yes, with a computed file |

```mermaid
flowchart TB
  O["Open<br/>evidence raises or lowers the score"]
  O -->|"70% share and 3x the second"| L["Leading"]
  O -->|"read or computed clue + file + coverage"| X["Excluded<br/>kept in the record"]
  L --> C{"board.py check"}
  C -->|pass| R["Reported"]
  C -->|fail| O
```

- **Unlisted share.** Each level keeps a share for places that are not on the board, so a lone candidate starts at 50%, not 100%. If this share is larger than the leader's, `next` says to add candidates.
- **Groups.** Clues with the same `--group` have one origin. Only the strongest counts for each candidate.
- **Matches.** `check` fails if a match also supports a rival, because the feature is a shared design. It warns if no rival was compared.
- **Search coverage.** `board.py searched` records each search as results, none, blocked or skipped. The report lists the ones that did not run.
- For a district, area or road, the evidence must cover at least half of it before it can be excluded.
- Support for a house also counts for its street and town. Evidence against a house does not count against the street.
- `check` fails if, for example, the leading candidate has no read or computed evidence, or a street-level answer has no evidence image.

## 6. External dependencies

No API keys are needed, except for the optional Google Cloud Vision search, which uses the user's `gcloud` login and project. No service run from China or Russia is used. The scripts refuse any site that `config/network.json` blocks or does not allow.

| Service | Used for | What is sent |
|---|---|---|
| Google (4 hosts) | Satellite tiles, street view | Candidate coordinates and tile numbers |
| Esri | Backup satellite tiles | Tile numbers |
| Overpass (3 servers) | OpenStreetMap features | Search areas and place names |
| Nominatim, Photon | Place search | Place names |
| Amazon S3 | Elevation tiles | Tile numbers |
| Bing | Reverse image and keyword search | The photo or crops, only with `--allow-upload`; search words |
| Google Cloud Vision | Reverse image search | The photo or crops, only with `--allow-upload --engines google` |
| Wikimedia Commons, Openverse | Reference photos | Venue names, search words, candidate coordinates |
| Mojeek, Qwant | Keyword search | Search words |
| Hugging Face | Model weights: `dinov2-small`, `clip-vit-base-patch32` | Nothing about the photo |
| PyPI, through `uv` | Python packages | Nothing about the photo |
| Wikipedia, GitHub | `refresh.py` only | Nothing about the photo |

Local requirements: Python 3.10+, `uv`, `curl`, and Chrome or Chromium for image search only. A GPU is optional.

## 7. Limits to know about

1. **The model provider receives the photo.** "Nothing uploads the photo" is true of the scripts. A hosted model still has to see the image.
2. **The host list covers only these scripts.** The agent's own web search, browser and any new code it writes are not restricted by it. `SKILL.md` tells the agent to follow the block list there too.
3. **Street view uses undocumented Google endpoints.** They can change without notice, and their terms need checking before any operational use.
4. **`check` confirms that files exist, not that they prove the claim.** The model also chooses the likelihood ratios, within the caps.
5. **Evidence is treated as independent.** Clues with one cause count once only if the model gives them the same group, so a share of 98% is not a 98% probability.
6. **The unlisted share is a fixed starting weight, not a measurement.** The score still means little unless real alternatives were added.
7. **There is no UK region pack**, so UK clues such as bin colours depend on the model and web search.
8. **There is no automated CI yet.** The repo has nine test files, which are run by hand.
