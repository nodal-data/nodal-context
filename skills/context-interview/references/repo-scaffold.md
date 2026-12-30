# Repo Scaffold

How Stage 0 lays the repo down and wires drift detection. Mechanical, do it once
per project.

## Lay down the files

1. **Run the bundled scaffold script** — do not copy files by hand. Resolve the
   script from the directory containing the loaded `context-interview/SKILL.md`:

   ```
   python3 <resolved-skill-directory>/scripts/scaffold.py <target-dir>
   ```

   Resolve the default `../analytics-context/` from the user's project root,
   display the absolute destination, and confirm it if not already authorized. The
   bundled manifest is the single source of truth for the file list. It copies two
   layers and then self-checks:

   - **The template** (the authorable content): empty `company/` (including
     `_terms-template.yaml`, copied to `company/terms.yaml` only if a word is contested), a
     `_domain-template/` with `metrics/`, root `methods/`, `entities/`,
     `evals/seeds/`, `AGENTS.md`, `CLAUDE.md`
     (consumption-first — how an agent answers questions from this repo),
     `AUTHORING.md` (how to edit it), `README.md` (the end-user getting-started
     doc), and `context.config.yaml`. `AGENTS.md` and `CLAUDE.md` make the
     generated repo directly usable by agents; the installable `analytics-plan`
     skill adds plan approval, multi-source evidence, and uncertainty scoring.
   - **The support set**: `.github/workflows/`, `.ci/`, `schemas/`,
     `acf_runtime/`, `eval_harness/`, repo-local extraction, migration, matching,
     coverage, observed-review, notebook, encryption and regression scripts, and
     `SPEC.md`. Use the bundled manifest for the exact list. Deterministic
     validation is local; model-assisted lint/evaluation needs the customer's
     configured model access. Notebook and warehouse execution is explicit,
     never a side effect of scaffolding or ordinary PR validation.

   **Hard gate: do not proceed to Stage 1 until the script's self-check passes**
   (run the same resolved scaffold script with `--check <target-dir>`; it exits
   0). A repo that skips
   part of the support set ships broken CI — this is exactly how a missing
   `schemas/` or `eval_harness/` turns into red workflows on the customer's first PR.

2. Once complete configured dbt manifests are available, establish the baseline:
   `python .ci/drift.py --update-baseline --manifest <source_id>=<path>` writes
   `.ci/lineage-baseline.json` (the snapshot drift compares against). The scaffold
   script never overwrites an existing baseline. Include it in a commit only
   when the user requests committing; missing source coverage is not a baseline.
3. For each domain discovered in Stage 2, copy `_domain-template/` to
   `domains/<domain>/` and fill it in. The copied `entities.yaml` is for
   domain-specific status/type values only — subject entities (customer,
   channel, geography, …) go in `entities/<group>.yaml` (copy
   `entities/_entity-template.yaml`), even when there is only one domain.
4. Replace the `[company]` placeholder in `README.md` and `CLAUDE.md` with the
   company name (from the analyst or their website — never from a schema).
5. **Initialize the repo.** Run `git init -b main` in the target dir — pin the
   branch explicitly rather than inheriting the machine's `init.defaultBranch`
   (often still `master`); the wrap-up push instructions and PR workflow assume
   `main`. Preserve an existing repository's branch and work. Commit only when
   explicitly requested, after reviewing the intended paths; do not stage local
   queues, briefs, credentials or execution evidence. Remote creation, pushing
   and publication also require the user's instruction.

## Wire `context.config.yaml` (do not defer this)

This is the file that keeps "context separate from lineage" safe.

**One cheap question up front (breadth-first):** before recording any source, ask
*"Which data platforms do your dashboards run on — just Snowflake, or a mix (e.g.
Snowflake + BigQuery + Postgres)?"* Capture only the *list*, not full source details.
If it's one platform, set the top-level `warehouse:` and leave every source without a
`warehouse:` — done. If it's several, set the top-level `warehouse:` to the most
common one (the default) and plan to tag the others' sources with `warehouse:` lazily,
as each domain that uses them is reached. Don't enumerate every source now.

**`repo:` is the durable CI identity — never a local path.** The analyst points you
at a *local* dbt clone for extraction (Stage 0); that path is session state and must
never be written to `context.config.yaml` — the drift workflow clones `repo:` in CI,
and an absolute machine-local filesystem path can never work there. Don't ask the
analyst for the GitHub path either — derive it: run
`git -C <local-dbt-path> remote get-url origin`, normalize to `github.com/org/repo`,
and confirm in one line ("I'll record `github.com/acme/acme-dbt` as the source CI
clones for drift — right?"). Record the branch they actually build from as `ref:`.
If the clone has **no remote** (a local-only project), **omit `repo:` entirely** and
flag it — `collect_manifests.py` then reports the source as unchecked instead of
failing on an uncloneable path — and re-raise it at wrap-up when the context repo
goes to GitHub (see `SKILL.md`). `.ci/validate.py` warns on local-looking `repo:`
values on every PR as a backstop.

Then, as you discover each domain's tables (Stage 2, Q4), record the lineage pointer:

```yaml
version: "0.3"
warehouse: snowflake                # default platform; per-source `warehouse:` overrides it
lineage_sources:
  - id: dbt_core
    type: dbt                       # dbt | sqlmesh | raw_sql | none
    repo: github.com/acme/acme-dbt  # no `warehouse:` → inherits the default
    ref: main
    manifest_path: target/manifest.json
  # add a per-source `warehouse:` only when that source is on a non-default platform:
  # - id: dbt_bq_marketing
  #   type: dbt
  #   warehouse: bigquery
  #   repo: github.com/acme/marketing-dbt
  #   ref: main
  #   manifest_path: target/manifest.json
domains:
  <domain>:
    lineage:
      - source: dbt_core
        models: [<model_a>, <model_b>]
time_tokens:
  calendar: [last_month, last_quarter, last_year, ytd, all_time]
  fiscal: [last_fiscal_quarter, fiscal_ytd]
fiscal_calendar: {year_start_month: 1}
variants: {max_per_seed: 20}
verified_sql:
  encryption: none  # explicit local-only; configure age/sops for portable ciphertext
  decrypt_to: evals/verified/
```

A domain's platform is **derived** from the sources its `lineage:` references — there
is no per-domain warehouse field. A domain whose models span two platforms simply
lists one lineage entry per source (the array already supports this); don't invent a
federated marker.

If there is no dbt project, set `type: none` and list the raw table names. Without
a supported manifest, report lineage as unchecked; do not promise automatic
warehouse column monitoring. Every domain still needs a lineage pointer. Confirm
fiscal boundaries and supported time tokens rather than guessing them. Encryption
keys and credentials remain customer-controlled; never put private keys in config.

## Working-branch review and merge approval

- Auto-extracted stubs are written proposed working-branch content.
- Metrics, methods and seeds gain approval only through protected human-reviewed
  merge and live authority for the exact revision. Simulated answers remain proposed.
- New authored objects omit approval-status fields and Markdown status comments.
  Record unresolved questions as review notes and structured open decisions.
  Runtime eligibility reflects unresolved decisions, blocked dependencies and
  authority evidence; it is not a status to write into authored context.

### dbt draft

When a dbt project is present it's the richest draft source — prefer it over raw
schema. Run `scripts/dbt_extract.py` and draft from its findings per
`references/dbt-extraction.md`. Two rules on top of the discipline above:

- Every dbt-derived stub also carries a `# dbt-derived (<node id>)` tag, so its
  origin is auditable in the PR.
- The extractor reports an `unavailable` list (what dbt didn't provide — e.g. no
  exposures, no `accepted_values`); elicit those by hand in the relevant stage rather
  than leaving silent gaps.

## Locating an existing context repo (Stage 0 discovery)

A context repo is identified by `context.config.yaml` at its root. When Stage 0
gathers candidates, search only the common places — **never a full-disk scan or an
unbounded `find` over the whole home directory** (slow, intrusive,
permission-heavy). This bounded loop covers everything within three levels down of
the current directory and its 2–3 nearest ancestors, excludes distribution
`template/` and `examples/` copies (false positives), and dedupes overlapping
anchors; it runs in well under a second:

```
{ for d in . .. ../.. ../../..; do
    find "$d" -maxdepth 4 -name context.config.yaml \
      -not -path '*/.git/*' -not -path '*/node_modules/*' \
      -not -path '*/template/*' -not -path '*/examples/*' 2>/dev/null
  done; } | xargs -I{} realpath {} | sort -u
```

(Don't use bare `ls` globs — zsh aborts on an unmatched glob, silently finding
nothing.) For each hit, read the identity — don't present bare paths:

- company (the `README.md` title / `context.config.yaml`),
- domains wired in `context.config.yaml` and open proposed working-branch content count,
- `git -C <dir> log -1 --format='%an, %ar'` (who touched it last, when).

Offer candidates by identity and let the analyst pick, name a different path, give
a GitHub URL to clone, or say "fresh". If there are many hits (a machine used for
demos accumulates them), present the ~5 most recently committed and say how many
more exist. If they say they're continuing but nothing was found and they don't
know the path, prefer the GitHub URL — the remote is the durable home, and a fresh
clone is the same resume (below). Do not widen the search beyond this recipe; ask
instead.

## Updating an existing repo

If `context.config.yaml` already exists, do not overwrite. Read it, find which
domains are already captured, and resume — ask the analyst which domain to work on
rather than starting over. Append new seeds; never rewrite confirmed ones without
asking.

**A fresh clone (teammate handoff) is the same resume.** A teammate who clones the
context repo on another machine has committed authored content and the support
set. Run the installed skill's scaffold script with `--check <target-dir>` once to
confirm the clone is
intact, then resume as above. Customer-local inputs do **not** travel with the clone:

- **Plaintext verified SQL and decryption keys** stay local. Configured
  `.sql.age` / `.sql.sops` ciphertext does travel; its presence is not a passing
  regression. Decrypt explicitly with customer keys and a trusted executor, or
  repeat Stage 5. Never fabricate missing evidence.
- **`evals/captures/*`** (dashboard-verify captures + reconciliation reports) are
  gitignored — point-in-time generated output; re-run the skill for fresh ones.
  Learned playbooks in `evals/playbooks/` DO travel (committed), so a teammate's
  first dashboard read is already a deterministic replay.
- **Queues, runs, caches and source notebooks** stay local or in their original
  repositories. Notebook provenance is a pointer; rerun with matching pinned
  inputs before claiming fresh verification.
- **The local dbt clone.** When drafting a new domain, re-clone from the
  `lineage_sources[].repo` URL already recorded in `context.config.yaml` and
  `dbt parse` — don't ask the analyst where the project lives. If the new domain
  added models, refresh the drift baseline afterwards:
  `python .ci/drift.py --update-baseline --manifest <source_id>=<path>`.

To refresh an existing repo's CI support set (workflows, `.ci/`, `schemas/`,
repo-local scripts, `SPEC.md`, and `eval_harness/`) — e.g. after an installed
Nodal update ships fixes,
or to repair a repo scaffolded before the support set existed — run:

```
python3 <resolved-skill-directory>/scripts/scaffold.py --upgrade <target-dir>
```

Upgrade mode never touches authored content (`company/`, `domains/`, `entities/`,
`methods/`, `evals/`, `context.config.yaml`) and never overwrites
`.ci/lineage-baseline.json`. Preserve local evidence and ignore rules. Root agent
instructions are authorable too; review the support upgrade's report and reconcile
new consumer guidance explicitly rather than replacing customer instructions.
The command prints the path to a private `.nodal/migrations/scaffold-<hash>.md`
report with differences from incoming fresh templates, including ignore rules,
configuration and agent guidance. These differences include customer edits as
well as new template content: they are not an automatically applicable patch.
Missing authoring stubs are listed, not recreated. Review the report locally and
adopt only the changes appropriate to the customer's repo. Keep `.nodal/` ignored.

ACF 0.2 and legacy/mixed metric layouts cannot be upgraded in place as supported
inputs. Run the explicit `split_metrics.py <domain-dir> --check` first, then the
converter after reviewing its proposed conversion. Resolve remaining 0.3 approval,
ratio and definition requirements before setting `version: "0.3"` and upgrading.
The converter is the only legacy YAML reader; LookML is unsupported. Backups stay
under ignored `.nodal/migrations/`. Version/layout preflight failure must leave
the repo untouched. A later support-copy failure may need an upgrade retry; it
must not overwrite the preserved lineage baseline or authored files.
