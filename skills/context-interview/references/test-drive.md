# Test Drive — the 30-minute traversal

One domain, five confirmed answers, 3–6 seeds, a live delta, and an **honest depth
stamp**. The test drive is not a different product or a different artifact — it is
the full interview's state machine traversed on a hard question budget, stopping
early on purpose. Everything unasked becomes a proposed working-branch content stub, which is
already the resume queue: a deep pass later is just normal Stage-0 resume.

Every operating principle still applies unchanged: the analyst owns every
definition, no statistics in context, SQL only as pattern-not-paste query
patterns, one question at a time, every confirmed disambiguation emits a seed
immediately (`eval-seed-harvesting.md`).

Use the 0.3 per-metric layout and real approval metadata. If a metric needs an
unresolved ratio policy, family choice, method or unsupported expression, keep
that work draft and record it for the full interview. Notebook import and method
review do not add a sixth core topic or silently extend the time budget.

## When to enter

- **Offer it at the start.** Right after Stage 0 setup, ask: *"Full interview for
  this domain, or a 30-minute test drive — five core questions, a live check, and
  the rest drafted for later?"*
- **Time-pressure signals**, any time: "I've got half an hour", "quick version",
  "just the essentials", a calendar the analyst keeps checking.
- **Mid-session conversion.** A full interview running out of time doesn't just
  stop — jump to the test-drive close-out ritual below so the session still ends
  with a delta and a depth stamp instead of a trailing question.

Stage 0 is **not skippable**: repo scaffold / resume discovery, the warehouse
probe, and the platform question run as usual (silently where possible). One
budget adjustment: run the dbt extraction only if a manifest is already reachable
on disk — don't spend test-drive minutes waiting for a clone; note it as deferred
and move on. Same rule for query-history mining: mine only if the warehouse
probe already succeeded and the emitted SQL runs first try — never spend
test-drive minutes on privilege errors; defer instead. The exit disposition
report (Stage 0 step 6) still runs in full: a test drive may *defer* a source,
but it never leaves one without a recorded outcome.

## Company minimum (~2 minutes)

- **The company name — same rule, never inferred** from a database, schema, or
  table name. If you don't have it from the analyst or a URL, ask.
- One sentence for `overview.md`: *"What does the business sell, and who pays?"*
  Mark the rest of the overview draft.
- **Skip the terminology sweep.** Terms that surface incidentally while you work
  become proposed working-branch content stubs in `terminology.md` — captured, not chased.
  A word that means different metrics to different teams goes in `company/terms.yaml`
  once its metrics exist; with no confirmed rule, list the choices so agents ask.

## The five questions (the analyst picks the domain)

Use the combined indicator in `session-progress.md` throughout: five **core topics**
as the fixed anchor, estimated interview questions left, and the live check shown
separately. Include outstanding setup/company prompts and allowed follow-ups in
the estimate; five core topics does not promise five total user interactions.

Ask which domain (or dashboard) matters most right now; that's the one you do.
No dashboard in mind? Anchor on tables instead: *"Which 3–5 tables do analysts
query most often?"* — the most-queried table usually names the domain. (If
Stage 0's query-history findings exist, answer this yourself from the top
clusters' `tables[]` and just confirm: *"History says FCT_ORDERS is your
most-queried table — is that the domain to do?"*)
Each confirmed answer is written to its ACF home **and emits its seed at the
moment of confirmation** — same rule as the full interview, no batching.

1. **Grain.** *"Which table is THE table for this, and what does one row
   represent?"* Probe hard — wrong grain is the #1 wrong-answer mode ("one row
   per session, or per session × service?"). → `domain.yaml` (canonical table,
   grain), `reference.md` Quick Reference.

   **Then ground the rest in the schema:** if the Stage-0 warehouse probe
   succeeded, pull this ONE table's column list now and run Q2–Q4 against it as
   a draft to react to (*"I see `client_id` and `client_uuid` — which one do
   joins use?"*). Reacting to real columns is faster and more accurate than free
   recall. One table only — the budget doesn't cover a schema tour. That
   question is the model for Q2–Q4: pose them as selections among the real
   columns/definitions on screen, per SKILL.md "Selection beats confirmation".
2. **The one ambiguous entity — and its ID.** *"When someone asks about this
   domain, which word could mean two different things in the data?"* Disambiguate
   just that one, then: *"Which ID field identifies it — and is there more than
   one ID for the same thing?"* Listen for: which entities it's confused with,
   the cardinality between them, join keys, business key vs surrogate key,
   legacy ID systems. → entity file + seed.
3. **Top metrics (2–3, cap it).** *"What are the two or three numbers people ask
   for most — and for each, what's the definition and the single biggest way to
   get it wrong?"* Listen for: exact formulas, time-grain conventions (trailing
   7 days vs calendar month), which table/column feeds each. One caveat per
   metric is the budget; further caveats become draft stubs. If Stage-0 mining
   produced conflict groups touching this domain's tables, they ARE the metric
   questions — ask them verbatim. → `metrics/*.yaml` + a seed per metric.
4. **The standard hygiene filter.** *"Which filter does every correct query here
   apply that a newcomer would forget?"* Listen for: flag columns (`is_test`,
   `is_internal`), status values to exclude, and the cases where the filter
   should NOT apply. → `reference.md` Quick Reference + seed.
5. **The one silent failure.** *"If a new analyst wrote the obvious query, where
   would the answer look plausible and be wrong?"* Listen for: timezone traps,
   NULL semantics (blank-but-meaningful values), historical vs current-state
   tables, similarly-named tables at different grains. → `known-issues.md`, an
   `IF … DO NOT …` routing trigger in `reference.md`, and a seed — the
   highest-value one of the session.

Before every next question, including the allowed follow-up, use the loop:
**process answer → update agenda and counts → display progress → ask next question**.
For a selection tool, send the line as a visible assistant message immediately
before the call, even if unchanged. Use the missing-count fallback in
`session-progress.md` instead of omitting the line; retain the five-topic budget.

**Budget discipline:** one follow-up per question, then write and move on. When
the analyst opens a rich vein (they will), capture the items as draft stubs with
a one-line note and keep going — the stubs are the deep-pass agenda, and chasing
them now is how a test drive fails the analyst. Forced choices are cheaper than
open probes — picking among real candidates is faster than free recall — so the
selection doctrine tightens the budget; it never threatens it.

## Mini live verification (~2–3 questions)

Run `live-verification.md` as written, at reduced n: the silent-failure question
plus one or two dashboard questions. Same off/on/truth flow, same seed upgrades,
same mismatch harvesting. One honesty requirement in the summary: **say the n** —
*"3 questions is a smoke test, not a measurement"* — small-n deltas are swingy
and must not print as false precision.

## Close-out ritual (mandatory — this is what makes a test drive safe)

The strategic risk of a test drive is shallow context masquerading as coverage.
The close-out prices the shallowness visibly. Never skip it, even when time ran
out — especially when time ran out.

1. **Depth-stamp the domain** in its `context.md` (narrative file, no schema
   impact): `_Test-drive capture (YYYY-MM-DD): five core questions confirmed;
   N drafts open._`
2. **Note it on the roster** in `company/org-structure.md`: the row's `Status`
   column keeps its normal meaning (owner draft/confirmed — don't overload it);
   add the depth to the **Notes** section instead:
   `<domain>: test-drive capture (YYYY-MM-DD), N drafts open.`
3. **Print the close:** the live delta (with its n), the confirmed count, the
   open-draft count, and the punch list (anything still wrong with context on,
   plus the deferred stubs).
4. **Offer the next step, punch-list-first:** *"The deep pass on this domain
   starts from exactly this list — want to book it, or test-drive another domain
   first?"* Depth goes where the measurement says it pays, not everywhere by
   default.
5. **Preserve the work** per the "Pausing a session" rules in `SKILL.md`. Commit
   only when requested, with a message naming where work stopped and reviewed
   draft files included. Keep local queues, briefs and run evidence out of Git.
6. **Offer to use the context now.** After the punch list and repo next steps,
   finish with this choice — do not make the analyst infer how to get value from
   what they just built:

   > **Try it now — ask your first question.**
   >
   > - **Ask directly (fastest):** in Claude Code or Codex, ask a business
   >   question in plain English. From the context repo, the `CLAUDE.md` or
   >   `AGENTS.md` instructions route the answer through the confirmed context
   >   and read-only warehouse connection.
   > - **Use self-service analytics (reviewable):** invoke `analytics-plan`
   >   (`/nodal-analytics:analytics-plan` in Claude Code; `$analytics-plan` in
   >   Codex) for an explicit interpretation and plan, approval before read-only
   >   SQL, and post-query verification.
   >
   > Other available workflows: `verify-result` audits SQL and results against
   > the approved plan; `challenge-result` gives a completed answer an independent
   > second review; `dashboard-verify` reconciles an answer with a trusted
   > dashboard; and `context-interview` records a newly resolved definition or
   > caveat back into context.
   >
   > **Which path do you want, and what's your first question?**

   Keep the skill list this short and action-oriented. `setup-nodal` and
   `analyst-handoff` remain available, but they are setup/transition workflows,
   not ways to answer the analyst's next business question.

## Guardrails

- **The budget is hard.** A test drive that becomes a two-hour interview has
  failed the analyst's trust; if there is genuinely more appetite, close the fast
  pass properly first, then continue as a normal full-interview session.
- **Never present a domain captured on a test drive as covered.** The depth stamp and draft
  count travel with every summary, resume message, and PR description.
- **Don't invent to fill the gaps** the budget leaves — `_To be confirmed by
  [owner]._` + proposed working-branch content, as always. A test drive changes how much you ask,
  never how much you assume.
