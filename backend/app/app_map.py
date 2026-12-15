"""The map of the application: endpoints grouped in areas, built from traffic.

It is rebuilt whenever traffic, scope or filter change. What the hunter did is
kept: a path written by hand (`pinned`) decides where traffic goes before any
heuristic, an endpoint placed by hand stays in its area, what was removed stays
removed. Everything else is recomputed.
"""

import hashlib
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable

from sqlmodel import Session, col, delete, or_, select, update

from app.core.db import engine
from app.exclusion import is_data
from app.models import (
    Endpoint,
    Exchange,
    Exclusion,
    FunctionalArea,
    NoteLevel,
    Project,
)
from app.notes import move_notes, targets_with_notes
from app.paths import (
    STATIC,
    Location,
    area_prefixes,
    is_static,
    matches,
    specificity,
    templates,
    without_query,
)

_CHUNK = 1000

# Noise is not part of the application; what is out of scope is, and is marked.
on_the_map = or_(
    col(Exchange.excluded_by).is_(None),
    col(Exchange.excluded_by) == Exclusion.scope,
)


def endpoint_key(host: str, path: str) -> bytes:
    """Paths can be longer than an index allows."""
    return hashlib.sha256(f"{host} {path}".encode()).digest()


def rebuild(session: Session, project_id: uuid.UUID) -> None:
    """Bring the map up to date. Does not commit."""
    session.flush()
    lock = select(Project.id).where(Project.id == project_id).with_for_update()
    if session.exec(lock).first() is None:
        return
    endpoints = list(
        session.exec(select(Endpoint).where(Endpoint.project_id == project_id))
    )
    endpoints, static = _assign_traffic(session, project_id, endpoints)
    _assign_areas(session, project_id, endpoints, static)


def _assign_traffic(
    session: Session, project_id: uuid.UUID, endpoints: list[Endpoint]
) -> tuple[list[Endpoint], set[uuid.UUID]]:
    """Point every exchange to its endpoint.

    Returns the endpoints that remain, and which are only static files.
    """
    now: dict[uuid.UUID, uuid.UUID | None] = {}
    by_location: dict[Location, list[uuid.UUID]] = defaultdict(list)
    active: set[Location] = set()
    for exchange_id, method, host, path, media_type, endpoint_id in session.exec(
        select(  # type: ignore[call-overload]
            Exchange.id,
            Exchange.method,
            Exchange.host,
            Exchange.path,
            Exchange.media_type,
            Exchange.endpoint_id,
        )
        .where(Exchange.project_id == project_id)
        .where(on_the_map)
    ):
        now[exchange_id] = endpoint_id
        by_location[host, without_query(path)].append(exchange_id)
        # A page or data behind a static name is worth a look.
        if is_data(media_type) or not is_static(method, path):
            active.add((host, without_query(path)))

    noted = targets_with_notes(session, project_id, NoteLevel.endpoint)
    target: dict[Location, Endpoint] = {}
    fixed: dict[str, list[Endpoint]] = defaultdict(list)
    for endpoint in endpoints:
        if endpoint.pinned:
            fixed[endpoint.host].append(endpoint)
    for pins in fixed.values():
        pins.sort(key=lambda e: specificity(e.path), reverse=True)
    for host, path in by_location:
        for pin in fixed[host]:
            if matches(pin.path, path):
                target[host, path] = pin
                break

    found = templates(loc for loc in by_location if loc not in target)
    wanted: dict[Location, list[Location]] = defaultdict(list)
    for (host, path), template in found.items():
        wanted[host, template].append((host, path))
    free = {(e.host, e.path): e for e in endpoints if not e.pinned}
    obsolete = {e.id: e for where, e in free.items() if where not in wanted}
    for (host, template), locations in wanted.items():
        known = free.get((host, template))
        if known:
            endpoint = known
        else:
            # `/a/x-1` and `/a/y-2` have become `/a/{slug}`: one of them turns
            # into it, so that links to it and its place survive.
            before = Counter(now[i] for where in locations for i in by_location[where])
            merged = [
                obsolete[i]
                for i in before
                if i is not None and i in obsolete and not obsolete[i].removed
            ]
            if merged:
                endpoint = max(
                    merged, key=lambda e: (e.placed, e.id in noted, before[e.id])
                )
                del obsolete[endpoint.id]
            else:
                endpoint = Endpoint(project_id=project_id, host=host, path="", key=b"")
                endpoints.append(endpoint)
            endpoint.path = template
            endpoint.key = endpoint_key(host, template)
            session.add(endpoint)
        target.update(dict.fromkeys(locations, endpoint))
    session.flush()

    changed: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for location, exchange_ids in by_location.items():
        endpoint_id = target[location].id
        changed[endpoint_id] += [i for i in exchange_ids if now[i] != endpoint_id]
    for endpoint_id, ids in changed.items():
        for start in range(0, len(ids), _CHUNK):
            session.exec(
                update(Exchange)
                .where(col(Exchange.id).in_(ids[start : start + _CHUNK]))
                .values(endpoint_id=endpoint_id)
            )
    session.exec(
        update(Exchange)
        .where(col(Exchange.project_id) == project_id)
        .where(~on_the_map)
        .where(col(Exchange.endpoint_id).is_not(None))
        .values(endpoint_id=None)
    )
    for old in noted & obsolete.keys():
        # The notes follow the requests.
        heirs = Counter(
            target[location].id
            for location, exchange_ids in by_location.items()
            for i in exchange_ids
            if now[i] == old
        )
        if heirs:
            move_notes(session, old, heirs.most_common(1)[0][0])
            noted.discard(old)
    # The traffic may only be hidden by the filter: what was decided stays.
    gone = {
        e.id for e in obsolete.values() if not (e.placed or e.removed or e.id in noted)
    }
    for endpoint in obsolete.values():
        if endpoint.id in gone:
            session.delete(endpoint)
    session.flush()
    static = {e.id for e in target.values()}
    static -= {target[location].id for location in active}
    return [e for e in endpoints if e.id not in gone], static


def _area_name(host: str, prefix: str) -> str:
    if prefix == STATIC:
        return "Static files"
    return f"/{prefix}" if prefix else host or "Unknown host"


def _assign_areas(
    session: Session,
    project_id: uuid.UUID,
    endpoints: Iterable[Endpoint],
    static: set[uuid.UUID],
) -> None:
    areas = list(
        session.exec(
            select(FunctionalArea)
            .where(FunctionalArea.project_id == project_id)
            .order_by(col(FunctionalArea.position))
        )
    )
    by_origin = {(a.host, a.prefix): a for a in areas if a.host is not None}
    position = areas[-1].position + 1 if areas else 0
    visible = [e for e in endpoints if not e.removed]
    existing = {(a.host, a.prefix or "") for a in areas if a.host is not None}
    prefixes = area_prefixes(
        ((e.host, e.path) for e in visible if e.id not in static), existing
    )
    origins = {
        e.id: (e.host, STATIC if e.id in static else prefixes[e.host, e.path])
        for e in visible
    }
    for origin in sorted({origins[e.id] for e in visible if not e.placed}):
        if origin not in by_origin:
            host, prefix = origin
            area = FunctionalArea(
                project_id=project_id,
                name=_area_name(host, prefix),
                position=position,
                host=host,
                prefix=prefix,
            )
            position += 1
            session.add(area)
            areas.append(area)
            by_origin[origin] = area
    session.flush()
    for endpoint in visible:
        if not endpoint.placed:
            area = by_origin[origins[endpoint.id]]
            endpoint.area_id = None if area.removed else area.id
    session.flush()

    used = {e.area_id for e in endpoints}
    used |= targets_with_notes(session, project_id, NoteLevel.area)
    unused = [
        a.id
        for a in areas
        if a.host is not None and not (a.edited or a.removed or a.id in used)
    ]
    session.exec(delete(FunctionalArea).where(col(FunctionalArea.id).in_(unused)))


def main() -> None:
    """At every start: the heuristics may have changed, or be new."""
    with Session(engine) as session:
        for project_id in session.exec(select(Project.id)).all():
            rebuild(session, project_id)
            session.commit()


if __name__ == "__main__":
    main()
