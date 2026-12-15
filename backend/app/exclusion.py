"""Which traffic does not belong in a project: out of scope, or noise.

The same rule is applied twice: to what Burp has, before importing it, and to
what is stored, whenever the scope or the filter changes. Stored exchanges are
hidden, never deleted.
"""

import posixpath
import uuid
from collections import defaultdict
from collections.abc import Sequence, Set
from dataclasses import dataclass
from urllib.parse import urlsplit

from sqlmodel import Session, col, select, update

from app.models import (
    Classification,
    Exchange,
    Exclusion,
    Project,
    ScopeRule,
    ScopeRuleBase,
    ScopeRuleInput,
    Verdict,
)
from app.scope import evaluate, parse_pattern

_CHUNK = 1000


@dataclass(frozen=True)
class Filter:
    extensions: frozenset[str]
    hosts: frozenset[str]
    # None when the project has no confirmed scope: nothing is out of it.
    scope: Sequence[ScopeRuleBase] | None

    def exclude(
        self, method: str, host: str, path: str, *, secure: bool | None, is_data: bool
    ) -> Exclusion | None:
        """Why this request is left out, if it is.

        `host` may carry a port. `is_data`: the response is a page or data,
        whatever the extension says. `/account/x.css` answered with the account
        page is a finding (web cache deception), not a stylesheet.
        """
        scheme = "http" if secure is False else "https"
        try:
            url = urlsplit(f"{scheme}://{host}{path}")
            name = url.hostname
            if not name:
                return None
            if self.scope is not None:
                verdict, _ = evaluate(self.scope, url.geturl())
                if verdict == Verdict.out_of_scope:
                    return Exclusion.scope
        except ValueError:
            return None  # malformed: for the hunter to judge
        labels = name.split(".")
        parents = {".".join(labels[n:]) for n in range(len(labels))}
        noise = parents & self.hosts
        if noise and not self._is_target(name, url.port, noise):
            return Exclusion.host
        extension = posixpath.splitext(url.path)[1].removeprefix(".").lower()
        if extension in self.extensions and method in ("GET", "HEAD") and not is_data:
            return Exclusion.asset
        return None

    def _is_target(self, host: str, port: int | None, noise: Set[str]) -> bool:
        """Whether the scope names this host as precisely as the filter does.

        With `*.mixpanel.com` in scope, `mixpanel.com` is not noise. With
        `*.shop.com` in scope, `cdn.shop.com` still can be.
        """
        for rule in self.scope or ():
            pattern = parse_pattern(rule.pattern)
            if rule.classification != Classification.in_scope or not pattern.host:
                continue
            named = "." + pattern.host.removeprefix("*.")
            if pattern.matches_host(host, port) and all(
                named.endswith(f".{entry}") for entry in noise
            ):
                return True
        return False


def is_data(media_type: str) -> bool:
    return (
        any(kind in media_type for kind in ("html", "json", "xml"))
        and "svg" not in media_type
    )


def confirmed_rules(session: Session, project_id: uuid.UUID) -> list[ScopeRuleInput]:
    statement = (
        select(ScopeRule)
        .where(ScopeRule.project_id == project_id)
        .order_by(col(ScopeRule.position))
    )
    return [ScopeRuleInput.model_validate(rule) for rule in session.exec(statement)]


def load_filter(session: Session, project: Project) -> Filter:
    scoped = project.scope_confirmed_at is not None
    return Filter(
        extensions=frozenset(project.excluded_extensions),
        hosts=frozenset(project.excluded_hosts),
        scope=confirmed_rules(session, project.id) if scoped else None,
    )


def refresh(session: Session, project: Project) -> None:
    """Hide or show again what is stored, by the current rules. Does not commit."""
    session.flush()
    rules = load_filter(session, project)
    rows = session.exec(
        select(  # type: ignore[call-overload]
            Exchange.id,
            Exchange.method,
            Exchange.host,
            Exchange.path,
            Exchange.secure,
            Exchange.media_type,
            Exchange.excluded_by,
        ).where(Exchange.project_id == project.id)
    )
    changed: dict[Exclusion | None, list[uuid.UUID]] = defaultdict(list)
    for exchange_id, method, host, path, secure, media_type, current in rows:
        reason = rules.exclude(
            method, host, path, secure=secure, is_data=is_data(media_type)
        )
        if reason != current:
            changed[reason].append(exchange_id)
    for reason, ids in changed.items():
        for start in range(0, len(ids), _CHUNK):
            session.exec(
                update(Exchange)
                .where(col(Exchange.id).in_(ids[start : start + _CHUNK]))
                .values(excluded_by=reason)
            )
