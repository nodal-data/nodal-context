"""Contested terms: which metric a word means, for whom (company/terms.yaml).

Rules are data so every reader applies the same one. This module never sees who
is asking: the caller supplies the team from trusted identity, never the question.
"""
import re

PATH = "company/terms.yaml"
RULE_ORDER = """\
1. A measure named in the question wins.
2. If the word stands alone (only plain words and dates around it), use the rule
   for the asker's team, then the default. Always state the assumption.
3. If the word is qualified, another team is named, or there is no rule, ask.

The asker's team comes from trusted identity, never from the question. If the team
is unknown, use the default or ask. A rule marked not ready is not applied and does
not fall back to another rule: ask."""


def add_terms(registry, data):
    """One node per term, so approval, impact and digests treat it like a metric."""
    from .registry import Node, text_key
    registry.teams = data.get("teams", {})
    for name, rule in data["terms"].items():
        registry.term_rules.append((name, rule))
        key = "term:" + text_key(name)
        if key not in registry.nodes:
            registry.nodes[key] = Node(key, "term", "", PATH, {"name": name, **rule})


def check_terms(registry):
    from .registry import text_key
    owners = {}
    for name, rule in registry.term_rules:
        field = f"terms/{name}"
        node = registry.nodes["term:" + text_key(name)]
        for choice in rule["choices"]:
            if registry.resolve(choice, "") is None:
                registry.error("term.metric", PATH, field + "/choices", f"unknown metric {choice!r}", choice)
            else:
                node.dependencies.add("metric:" + choice)
        rules = [("default", rule["default"])] if "default" in rule else []
        for team, metric in rule.get("by_team", {}).items():
            rules.append((f"by_team/{team}", metric))
            if team not in registry.teams:
                registry.error("term.team", PATH, f"{field}/by_team/{team}", f"unknown team {team!r}; add it to teams")
        for where, metric in rules:
            if metric not in rule["choices"]:
                registry.error("term.choice", PATH, f"{field}/{where}", f"{metric!r} is not one of this term's choices", metric)
        for word in [name, *rule.get("aliases", [])]:
            key = text_key(word)
            if key in owners:
                registry.error("term.duplicate", PATH, field, f"{word!r} is already used by term {owners[key]!r}; case is ignored")
                continue
            owners[key] = name
            for metric in registry.metrics:
                qualified = metric.id.removeprefix("metric:")
                if key in (text_key(metric.data["name"]), text_key(qualified)):
                    registry.error("term.metric_name", PATH, field,
                                   f"{word!r} is the exact name of metric {qualified}; a named metric always wins, so rename or remove the term", metric.id)
                elif (key in {text_key(a) for a in metric.data.get("aliases", [])}
                      and qualified != rule.get("default")):
                    registry.error("term.metric_alias", PATH, field,
                                   f"{word!r} is also an alias of {qualified}; remove that alias from {metric.path}, "
                                   "or make the metric this term's default", metric.id)


def term_records(registry):
    """Normalized rules with canonical metric IDs and per-rule readiness."""
    from .registry import text_key
    out = []
    for name, rule in registry.term_rules:
        node = registry.nodes["term:" + text_key(name)]
        # Drift blocks a term along with the changed choice. That block already sits on
        # the metric, so it disables only the rules that use it. A block that names the
        # term as a root, or sits on the term alone, disables every rule.
        choices = [registry.nodes[key] for key in node.dependencies if key in registry.nodes]
        own = {b for b in node.local_blockers if b in node.direct_blockers or not any(b in c.local_blockers for c in choices)}
        def target(metric):
            key = "metric:" + metric
            found = registry.nodes.get(key)
            # A blocked alternative must not disable a rule that points elsewhere.
            blockers = own | (found.blocking_reasons if found else {"reference.missing"})
            return {"metric": key, "ready": not blockers, "blockers": sorted(blockers)}
        out.append({"id": node.id, "term": name, "aliases": rule.get("aliases", []),
                    "choices": [target(m) for m in rule["choices"]],
                    "default": target(rule["default"]) if "default" in rule else None,
                    "by_team": {team: target(m) for team, m in rule.get("by_team", {}).items()},
                    "reason": rule.get("reason", ""), "approval_state": node.approval_state})
    return out


def render_terms(registry):
    """Markdown body shared by the compiled skill and eval adapter; "" without terms."""
    records = registry.terms()
    if not records:
        return ""
    def show(target):
        return f"`{target['metric'].removeprefix('metric:')}`" + ("" if target["ready"] else " (not ready)")
    parts = [RULE_ORDER]
    for item in records:
        lines = [f"### {item['term']}"]
        if item["aliases"]:
            lines.append("- Also: " + ", ".join(item["aliases"]))
        lines.append("- Choices: " + ", ".join(map(show, item["choices"])))
        for team, target in item["by_team"].items():
            lines.append(f"- {registry.teams[team]} (`{team}`): {show(target)}" + ("" if target["ready"] else "; ask"))
        others = "Other or unknown team" if item["by_team"] else "Default"
        if item["default"]:
            lines.append(f"- {others}: {show(item['default'])}" + ("" if item["default"]["ready"] else "; ask"))
        else:
            lines.append(f"- {others}: ask the user" if item["by_team"] else "- No rule: always ask the user")
        if item["reason"]:
            lines.append("- Why: " + " ".join(item["reason"].split()))
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


_DEFAULT = re.compile(r"\b(?:default(?:s|ed)?|assum(?:e|es|ed)|means|refers? to|(?:treat|interpret)(?:ed)? as)\b", re.I)


def _blocks(content):
    """(heading, text) for each paragraph or list item."""
    heading, lines = "", []
    for line in re.sub(r"<!--.*?-->", "", content, flags=re.S).splitlines() + [""]:
        title = re.match(r"#{1,6}\s+(.+)$", line)
        if title or not line.strip() or re.match(r"\s*(?:[-*+]|\d+\.)\s", line):
            if lines:
                yield heading, " ".join(lines)
            lines = []
        if title:
            heading = title[1]
        elif line.strip():
            lines.append(line)
    if lines:
        yield heading, " ".join(lines)


def warn_prose_defaults(registry):
    """Heuristic only: prose cannot be checked reliably, so this never errors."""
    from .registry import text_key
    if not registry.term_rules:
        return
    contested = {text_key(w): name for name, rule in registry.term_rules for w in [name, *rule.get("aliases", [])]}
    def pattern(word):
        return re.compile(r"(?<!\w)" + re.escape(word) + r"(?!\w)")
    # "net takings means ..." defines another metric, not the word "takings".
    longer = sorted({a for _, a in registry.aliases if a not in contested}, key=len, reverse=True)
    paths = ["company/terminology.md", *(f"domains/{d}/reference.md" for d in sorted(registry.domains))]
    for path in paths:
        file = registry.root / path
        if not file.is_file():
            continue
        for heading, text in _blocks(file.read_text()):
            if "terms.yaml" in text or not _DEFAULT.search(text):
                continue
            plain = text_key(text)
            for alias in longer:
                plain = pattern(alias).sub(" ", plain)
            for word, name in contested.items():
                if text_key(heading) == word or pattern(word).search(plain):
                    registry.warn("prose.term_default", path, "",
                                  f"may give a default for contested term {name!r}; keep the rule in {PATH} and point to it", "term:" + text_key(name))
