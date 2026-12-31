# AGENTS.md

Machine-readable orientation for AI systems consuming this repository.

## Purpose
This repo is the **business context layer** for Example Healthcare Company's
analytical data. It is read by agents at query time to provide semantic grounding
that schema metadata and dbt descriptions alone cannot. Built in Analytics Context
Format (ACF).

To serve this context to a whole team over MCP, see `SHARING.md`.

## Navigation
1. Read `company/overview.md` and `company/terminology.md`.
2. Identify the domain; read `domains/<domain>/reference.md` (the agent-facing
   retrieval doc — start here for query routing).
3. For entities, check `entities/*.yaml` (cross-domain) then
   `domains/<domain>/entities.yaml` (domain-specific).
4. For metrics, read `domains/<domain>/metrics/<name>.yaml` — honor `parameters` and
   `caveats`.

## Answering a data question
Agents without a skill system (Codex, Cursor) should follow these steps directly:
1. Read `company/terminology.md`.
2. Identify the domain; read `domains/<domain>/reference.md` **first**.
3. Honor every `IF … DO NOT …` routing trigger and `caveats`; when a "Common
   query patterns" block matches the question, start your SQL from its form.
4. Read `domains/<domain>/metrics/<name>.yaml` parameters before computing a metric;
   resolve ambiguous terms via the entity files in step 3 of Navigation.
5. Issue **read-only** SQL (SELECT only — never DDL/DML) via the warehouse MCP only.
6. If the context is silent on something the answer depends on, say so — do not
   invent a definition. Apply and state any caveat the answer relies on.

Use ACF 0.3 effective readiness: protected merge and live authority determine approval; open
decisions and blocked dependencies still prevent governed use. Resolve family/alias choices before selecting a
metric. Always read structured definitions/entities; add domain context for new
slices, decompositions and methods, and company orientation for unresolved questions.
Method questions use `methods/<slug>.md` with reviewed bindings, disclosures and
checks. Keep seed expectations, variants, verified SQL and local runs out of answer
generation; matching a seed does not transfer snapshot verification to a new date.

## Do NOT use this repo for
- Column types / schema (use the warehouse `information_schema`).
- dbt model definitions / lineage (use the dbt project).
- Statistics, row counts, frequencies (use the warehouse).
- Runnable SQL to copy-paste. (`reference.md` query patterns encode *form*, with
  `<placeholders>`; approved plaintext SQL is ignored under `evals/verified/`, while
  encrypted `.sql.age`/`.sql.sops` answer keys may be committed for trusted evaluation.)


## Commits

Every commit body must include:
Goal: What the user asked for and why, close to their own words. Not a summary of the diff.
Decisions: Choices you made that the user did not specify, or "none".
Unverified: Anything you did not test, or "none".
