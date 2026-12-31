"""ACF 0.3 adapter: expanded, validated registry -> format-neutral NCR.

Ground truth is never included in context components. Dependency definitions and
prose travel across domain boundaries; generic harness code sees only plain data.
"""
from pathlib import Path
import yaml

from acf_runtime import load_context
from acf_runtime.markdown import render_reference
from acf_runtime.terms import render_terms
from ..ncr import NCR
from ..seeds import seed_from_record


def _read(path):
    return path.read_text().strip() if path.is_file() else ""


def build_ncr(root, domains=None, *, branch_test=None):
    root = Path(root).resolve()
    registry = load_context(root, branch_test=branch_test)
    if registry.errors:
        raise ValueError("invalid ACF context:\n" + "\n".join(map(str, registry.errors)))
    if registry.governance["mode"] == "governed" and (not registry.governance["approved"] or registry.governance.get("freshness_state") == "unavailable"):
        raise ValueError("governed context unavailable: approval, freshness or dependencies blocked")
    from acf_runtime.governance import blocked_prose_domains
    hidden_prose = blocked_prose_domains(registry) if registry.governance["mode"] == "governed" else set()
    governed = registry.governance["mode"] == "governed"

    def closure(ids):
        found, pending = set(ids), list(ids)
        while pending:
            for dep in registry.nodes[pending.pop()].dependencies - found:
                found.add(dep)
                pending.append(dep)
        return found

    def prose_domains(ids):
        return {registry.nodes[k].domain for k in ids if registry.nodes[k].domain} - hidden_prose

    # Each piece is rendered once, then shared by domain context and linked_context.
    definition_text, method_text = {}, {}
    for key, node in registry.nodes.items():
        if node.kind in ("evalseed", "pattern", "term") or (governed and node.blocking_reasons):
            continue
        # Definitions may be visible for disambiguation, but never silently approved.
        title = f"# {key} (approval: {node.approval_state}; effective status: {node.effective_status})\n"
        definition_text[key] = title + yaml.safe_dump(node.data, sort_keys=False)
        if node.blocking_reasons:
            definition_text[key] += "\n\nBlocked: " + ", ".join(sorted(node.blocking_reasons))
        if node.kind == "method":
            method_text[key] = title + node.body
    reference_text = {d: render_reference(_read(root / "domains" / d / "reference.md"),
        {n.id.rsplit("#", 1)[1]: n.effective_status for n in registry.nodes.values()
         if n.kind == "pattern" and n.domain == d})[0] for d in set(registry.domains) - hidden_prose}
    reasoning_text = {d: _read(root / "domains" / d / "context.md") for d in reference_text}

    components, included = {}, {}
    contested = render_terms(registry)
    wanted, eligible = set(domains) if domains else set(registry.domains), set(registry.domains)
    if governed:
        from acf_runtime.governance import eligible_domains
        eligible = eligible_domains(registry)
        wanted &= eligible
        if not wanted:
            raise ValueError("governed context unavailable: selected domains are blocked")
    for domain in sorted(wanted & set(registry.domains)):
        node_ids = {n.id for n in registry.nodes.values() if n.domain == domain and n.kind in ("metric", "method", "entity", "domain")}
        node_ids.update(n.id for n in registry.nodes.values() if n.kind == "entity" and not n.domain)
        node_ids = closure(node_ids)
        prose = sorted({domain} - hidden_prose | prose_domains(node_ids))
        included[domain] = node_ids | set(prose)
        # In definitions, not orientation: these rules apply to every question.
        rules = ["# Contested terms (company/terms.yaml)\n\n" + contested] if contested else []
        shown = sorted(node_ids)
        components[domain] = {
            "definitions": "\n\n".join([*rules, *(definition_text[k] for k in shown if k in definition_text)]),
            "reference": "\n\n".join(reference_text[d] for d in prose),
            "reasoning": "\n\n".join([*(reasoning_text[d] for d in prose), *(method_text[k] for k in shown if k in method_text)]),
            "orientation": "\n\n".join(_read(root / "company" / name) for name in ("overview.md", "terminology.md")),
        }
    # A term rule or a qualified name can select a target outside the question's domain.
    # A target hidden by governance gets no entry, so it stays hidden.
    linked = {}
    for key in definition_text:
        node = registry.nodes[key]
        if node.kind in ("metric", "method") and (not node.domain or node.domain in eligible):
            ids = sorted(closure({key}))
            prose = sorted(prose_domains(ids))
            linked[key] = {"definitions": {k: definition_text[k] for k in ids if k in definition_text},
                           "reference": {d: reference_text[d] for d in prose},
                           "reasoning": {**{d: reasoning_text[d] for d in prose},
                                         **{k: method_text[k] for k in ids if k in method_text}}}
    ncr = NCR(seeds=[seed_from_record(record) for record in registry.seed_records()
                     if record["domain"] in wanted],
              definitions=registry.definitions(), context_components=components,
              capabilities={"matching", "methods", "coverage"},
              diagnostics=[vars(d) for d in registry.diagnostics], terms=registry.terms(),
              linked_context=linked, included=included,
              # Keyed by what governance leaves visible, like every other definition here.
              metric_references={n.id: registry.metric_reference(n.id, n.domain) for n in registry.metrics
                                 if n.id in definition_text})
    if registry.governance["mode"] == "branch-test":
        for component in components.values():
            component["orientation"] = "BRANCH TEST: proposed context; no approval or result verification claimed.\n" + component["orientation"]
    ncr.context_by_domain = {domain: ncr.context_for(domain) for domain in components}
    return ncr
