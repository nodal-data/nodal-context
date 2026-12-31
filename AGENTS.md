# Nodal Context Contributor Guide

This repository is the installable Nodal Analytics package and the canonical
source for Analytics Context Format (ACF), its seven skills, generated context
repositories, and the evaluation harness. `FINDINGS.md` is ignored local scratch;
do not edit or include it in package work.

## Product invariants

- Interview, do not silently extract: a human owns every confirmed definition.
- Keep qualitative business logic in context; statistics stay in the warehouse.
- Every confirmed disambiguation emits an eval seed.
- The eval harness remains format-agnostic; ACF is one supported adapter.
- Warehouse and browser actions are read-only. Nodal never handles credentials.
- `.nodal.local.json` is local, versioned configuration. Only `setup-nodal` writes
  it, and it stores classifications rather than errors or secrets.

## Canonical and generated files

The canonical specification is `skills/context-interview/references/SPEC.md`.
The root `SPEC.md` is an ignored local copy and is not a package input.
Root ACF files are canonical: `schemas/`, `template/`, `.ci/`, the
customer workflows, `scripts/`, and `eval_harness/`. The payload under
`skills/context-interview/` is a generated distribution mirror described by
`scripts/scaffold_manifest.py`; it is not another manually maintained source.
The canonical specification above is maintained directly, not generated.

Customer-only approval and drift workflows live in `template/.github/workflows/`.
The scaffold manifest installs them into the generated repo's `.github/workflows/`.
Do not put these workflows in the package repo's active `.github/workflows/`:
the package repo does not operate a customer governance ledger or lineage sources.

After editing a canonical artifact, run:

```bash
python3 scripts/sync_skill_payload.py --write
python3 scripts/sync_skill_payload.py --check
```

Never hand-edit generated payload files. The checker compares SHA-256 content and
executable modes while preserving actual dot paths. Upgrade scaffolds must
preserve `.ci/lineage-baseline.json` and authored
context.

An ACF field or path change must reconcile all affected canonical surfaces:
`skills/context-interview/references/SPEC.md`, `schemas/`, `template/`, the worked example, and
`skills/context-interview/` instructions.

## Skills and packaging

- Skills live only under `skills/`; `.claude/skills/*` are in-repo discovery
  symlinks. Do not create duplicate `.agents/skills` links.
- `.claude-plugin/` and `.codex-plugin/` describe the same root `skills/` tree.
- The plugin must not bundle an MCP server. Optional browser configuration lives
  in `setup-nodal/assets/` and is merged only with consent.
- Native plugin and skills.sh installation are alternatives on one host; docs
  must warn that installing both creates duplicate skill discovery.
- ACF `0.x` and plugin semver are independent; every published package change
  bumps plugin semver.

## Validation

Before running checks, activate a project virtual environment and install the
local test dependencies:

```bash
python3 -m pip install jsonschema pyyaml ruamel.yaml nbformat sqlglot
```

Run the direct test runner, not `pytest tests/` (these executable tests are not
pytest-discovered):

```bash
python3 scripts/run_tests.py
python3 scripts/lint_skills.py
python3 .ci/validate.py
python3 scripts/sync_skill_payload.py --check
claude plugin validate . --strict
```

Also validate `.codex-plugin/plugin.json` and the repo marketplace with the
repository checks. Do not mark a packaging migration complete until repository
and isolated installed-skill scaffold smoke tests pass.

The tracked clean-room harness under `scripts/integration/` is an opt-in release
test. Its offline preparation and assertion behavior is covered by the direct
test runner; real Claude, Codex, skills.sh, warehouse, and dashboard runs remain
maintainer-operated integration checks. Keep briefs, MCP configuration, browser
profiles, credentials, and host-specific settings in ignored local files. The
harness must never delete a caller-supplied directory.

The plugin eval suite under `quality/plugin-evals/` measures skill behavior
rather than packaging. Run it from the repository root with
`claude plugin eval . --eval-dir quality/plugin-evals --ablation with-without
--judge-model sonnet`; add `--no-publish` to keep the report local. It runs
every case with and without the plugin and reports the uplift Δ. Rules for
editing the suite: keep at least one should-not-fire case, give every case at
least one outcome grader (a `tool_used: Skill` check is display-only and never
moves Δ), keep `runs: 3`, keep the ablation, and keep the sonnet judge the
rubrics were calibrated against. Do not change a grader so that it always
passes; re-pilot and read the outputs whenever a rubric changes. Results are
gitignored and regenerated on every run. A full run costs roughly five dollars.

Commit, push, publish, and global agent configuration changes happen only when
the user explicitly requests them.

## Commits
Every commit body must include:
Goal: what the user asked for and why, close to their own words. Not a summary of the diff.
Decisions: choices you made that the user did not specify, or "none".
Unverified: anything you did not test, or "none".
