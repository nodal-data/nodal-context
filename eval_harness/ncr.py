"""Normalized Context Representation (NCR) — the intermediate every adapter maps into.

Per eval_harness/INTERFACE.md the format isn't the moat: every source (ACF, dbt docs,
raw markdown, …) collapses to this, and the delta is computed on it. Kept deliberately
small: the runner needs the seeds (ground truth) and a per-domain context blob to inject
for the context-on condition.
"""
from dataclasses import dataclass, field

# Contract version for the NCR shape + seed format (see INTERFACE.md "Versioning").
# Pre-1.0: the shape may change between minor releases without a deprecation cycle.
NCR_VERSION = 2


@dataclass
class Seed:
    question: str
    domain: str
    intent: str
    expected: dict          # {kind, must_include?, must_exclude?, entity?, value?, as_of?}
    provenance: str
    status: str             # draft | confirmed
    path: str = ""          # source file, for diagnostics
    ir: dict = field(default_factory=dict)  # optional structured decomposition
                            # {metric, dimensions?, filters?, grain?, time_window?}
                            # (schemas/ir.schema.json); empty for non-ACF sources
    approver: str = ""
    confirmed_at: str = ""
    variants: list = field(default_factory=list)
    verified_query_file: str = ""
    verification_source: dict = field(default_factory=dict)
    effective_status: str = ""
    blockers: list = field(default_factory=list)

    @property
    def eligibility(self):
        return self.effective_status or self.status

    @property
    def kind(self) -> str:
        return (self.expected or {}).get("kind", "")


@dataclass
class NCR:
    """seeds = ground truth (empty for non-ACF adapters); context_by_domain = the text
    injected for context-on, assembled from whatever the adapter found."""
    seeds: list = field(default_factory=list)
    context_by_domain: dict = field(default_factory=dict)
    definitions: dict = field(default_factory=dict)
    context_components: dict = field(default_factory=dict)
    capabilities: set = field(default_factory=set)
    diagnostics: list = field(default_factory=list)
    terms: list = field(default_factory=list)  # optional contested-term records
    metric_references: dict = field(default_factory=dict)  # metric -> definition for the judge only
    linked_context: dict = field(default_factory=dict)  # target -> component -> {piece: text}
    included: dict = field(default_factory=dict)  # domain -> pieces its components already hold

    def domains(self):
        names = set(self.context_by_domain) | {s.domain for s in self.seeds}
        return sorted(n for n in names if n)

    def seeds_for(self, domain, status="confirmed"):
        return [s for s in self.seeds
                if s.domain == domain and (status is None or s.eligibility == status)]

    def draft_count(self, domain):
        return sum(1 for s in self.seeds if s.domain == domain and s.eligibility == "draft")

    def context_for(self, domain, relation="unresolved", target=None) -> str:
        components = self.context_components.get(domain)
        if not components:
            return self.context_by_domain.get(domain, "")
        targets = [target] if isinstance(target, str) else list(target or [])
        linked = self._linked(domain, targets)
        # Linked definitions go first: they answer the question, and truncation cuts the end.
        parts = [linked["definitions"], components.get("definitions", ""),
                 components.get("reference", ""), linked["reference"]]
        is_method = any(self.definitions.get(t, {}).get("kind") == "method" for t in targets)
        if relation != "equivalent" or is_method:
            parts += [components.get("reasoning", ""), linked["reasoning"]]
        if relation in ("unresolved", "ambiguous", "related_only"):
            parts.append(components.get("orientation", ""))
        return "\n\n".join(p for p in parts if p)

    def _linked(self, domain, targets):
        """Text for targets outside the domain's own context, without repeating pieces."""
        held = self.included.get(domain, set())
        out = {}
        for name in ("definitions", "reference", "reasoning"):
            pieces = {}
            for target in targets:
                if target not in held:
                    pieces.update(self.linked_context.get(target, {}).get(name, {}))
            out[name] = "\n\n".join(text for key, text in pieces.items() if key not in held and text)
        return out
