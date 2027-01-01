# A general investigation tool: proposed architecture

This is a proposal, not something that exists in this repo. It generalises the pattern in [geo-sleuth](ARCHITECTURE.md) to other work, such as tracing payments, building timelines or reviewing case files.

## 1. When the pattern fits

Use it when all four are true:

1. The answer is one of many candidates that can be listed.
2. Each candidate is cheap to test.
3. The final answer can be proved by a method different from the one that found it.
4. A wrong lead can be caught before anyone acts on it.

If the third is missing, the tool only produces convincing guesses.

## 2. The core loop

```mermaid
flowchart LR
  A["Observe<br/>extract clues"] --> B["Propose<br/>list all candidates"]
  B --> C["Filter<br/>cheap fixed rules"]
  C --> D["Rank<br/>score what is left"]
  D --> E["Inspect<br/>model views the top few"]
  E --> F["Verify<br/>independent method"]
  F -->|proved| G["Human review"]
  F -->|not proved| B
```

The model is used where judgement is needed: observing, proposing and inspecting. Code does the filtering, ranking and arithmetic.

## 3. Components

```mermaid
flowchart TB
  UI["Case workspace<br/>questions, approvals, review"] --> P["Policy service<br/>purpose, permissions, budget"]
  P --> O["Investigator agent<br/>plans and judges"]
  O <--> L["Case ledger<br/>candidates, evidence, decisions"]
  O --> G["Tool gateway<br/>validates and authorises each call"]
  K["Domain pack<br/>instructions, tools, proof rules"] --> O
  K --> G
  P --> G
  G --> W["Isolated workers<br/>search, ranking, calculation"]
  W --> C["Connectors<br/>maps, records, documents"]
  W --> S["Evidence store<br/>hashed, read-only files"]
  S --> L
  L --> V["Verifier<br/>separate checks, no access to the agent's reasoning"]
  V --> UI
```

| Component | Responsibility | geo-sleuth today | What changes |
|---|---|---|---|
| Domain pack | Instructions, tools and proof rules for one kind of work | `SKILL.md`, `references/`, `regions/` | Give it a standard format |
| Agent | Plans and judges | Claude Code or similar | Keep it replaceable |
| Tool gateway | Checks inputs, permissions and cost | Direct shell commands | New |
| Workers | Run tools in isolation | Local `uv run` | Restrict the network outside the code |
| Case ledger | Candidates, evidence, decisions | `board.json` | Append-only, in a database |
| Evidence store | Original and derived files | Working folder | Hash every file and record what made it |
| Verifier | Tries to disprove the answer | `board.py check` | Make it independent and test the content |
| Policy service | Lawful purpose, approvals, audit | Written rules in `SKILL.md` | Enforce in code |

**The most important change is to enforce rules outside the model.** An instruction can be missed. A gateway that refuses the call cannot be talked round.

## 4. The tool contract

Every tool should declare the same facts, so the agent can plan with it and the gateway can control it.

```yaml
name: street_view.rank
kind: rank            # extract | generate | filter | rank | calculate | verify
inputs:  {query_image: file, candidates: candidate_set}
outputs: {ranking: candidate_scores, sheet: file}
deterministic: false  # the same inputs may give slightly different scores
sends_outside: [candidate_coordinates]
needs_approval: false
cost: {per_1000: "about 1 minute on a GPU"}
known_limits: "Weak when the season or viewpoint differs"
```

The runner, not the model, should record the inputs, tool version, time, output hash and exit code.

## 5. The case record

```mermaid
erDiagram
  CASE ||--o{ QUESTION : asks
  QUESTION ||--o{ CANDIDATE : has
  CANDIDATE ||--o{ EVIDENCE : "is supported or weakened by"
  CLUE ||--o{ EVIDENCE : provides
  TOOL_RUN ||--o{ ARTIFACT : creates
  ARTIFACT ||--o{ CLUE : contains
  QUESTION ||--o{ DECISION : "ends in"
  CASE ||--o{ APPROVAL : requires
  APPROVAL ||--o{ TOOL_RUN : permits
```

Three fixes to geo-sleuth's board belong here:

- **Source groups:** clues with the same origin share one group and are not counted twice.
- **An "unknown or not listed" candidate** in every question, so a lone candidate never scores 100%.
- **Search coverage:** record what was not searched as well as what was.

## 6. Verification

```mermaid
flowchart TB
  A["Proposed answer"] --> B{"Files and hashes valid?"}
  B -->|yes| C{"Re-running fixed calculations gives the same result?"}
  C -->|yes| D{"A second, independent method agrees?"}
  D -->|yes| E{"Did the search for contrary evidence find nothing decisive?"}
  E -->|yes| F["Person reviews and signs"]
  B -->|no| X["Return to the agent"]
  C -->|no| X
  D -->|no| Y["Report as an unproved lead"]
  E -->|no| X
```

The verifier receives the claim and the evidence, but not the investigator's reasoning, so it is less likely to repeat the same mistake.

## 7. How other domains fit

| | Geolocation | Payment tracing | Case timeline | Disclosure review |
|---|---|---|---|---|
| Candidates | Places | Transfer paths, accounts | Orders of events | Documents |
| Cheap filter | Map features, sun direction | Date, amount, currency | Clock and travel-time limits | Date, author, duplicates |
| Ranking | Image similarity | Path score | Fit with known times | Relevance to the issues |
| Proof | Sight lines, fixed features | Balances reconcile | No impossible movements | A lawyer's decision, with page reference |
| Main risk | A lookalike place | A coincidental match | Wrong device clocks | A missed document |

## 8. Controls needed for law enforcement

- **Purpose and authority** recorded before a case starts, and checked on each tool call.
- **Approval** before data leaves the system, before a private home or person is identified, and before the search widens.
- **Approved model hosting.** Case images may not be allowed to go to a public model service.
- **Audit log** that investigators cannot edit, including failed searches and rejected candidates.
- **Untrusted input:** text inside evidence must never be treated as an instruction.
- **Leads, not conclusions:** no arrest, charge or other action based only on the tool's output.
- **Measured error rates** for each domain, including how often it is confidently wrong.

## 9. Suggested first version

Start small: one agent, one machine and one process.

| Need | Start with | Move to when several people use it |
|---|---|---|
| Agent | An existing harness plus a domain pack | Agent API with your own loop |
| Tools | Python functions with typed inputs, exposed over MCP | Queued container jobs |
| Ledger | SQLite | Postgres |
| Evidence | Local folder named by file hash | Cloud Storage with retention locks |
| Network control | Container with a restricted proxy | The same, set centrally per case |
| Review | Generated HTML report | Web application |

Leave out multiple cooperating agents, a graph database and a custom interface until a real case shows they are needed.

```mermaid
flowchart LR
  A["1. Extract the core<br/>ledger, runner, evidence store"] --> B["2. Move geo-sleuth onto it<br/>same results as today"]
  B --> C["3. Add payment tracing<br/>with synthetic data"]
  C --> D["4. Add the verifier<br/>and measure errors"]
  D --> E["5. Add policy controls<br/>and multiple users"]
```

Payment tracing is a good second domain because it shares almost nothing with geolocation. Anything both need belongs in the core, and anything only one needs belongs in its domain pack. Synthetic data also gives known answers to measure against.

**No real case data should be used before step 5 is complete.**

## 10. Open decisions

1. Who is the first user: an investigator, an analyst or a developer?
2. Must everything, including the model, run in an approved environment?
3. Is the output an investigative lead, or could it be used in court? Court use needs much stricter records.
4. May the agent write and run new code during a case? It helps with unusual problems, but that code needs isolation, saving and review.
