from datetime import timedelta

from .logic import at, runs_on
from .store import is_valid_train_no


def pick_candidates(raw, ready, horizon_hours, have, max_new):
    """From RailRadar's 'trains between' reply, choose the soonest trains we don't have yet."""
    trains = ((raw or {}).get("data") or {}).get("trains") or []
    window_end = ready + timedelta(hours=horizon_hours)
    best = {}
    for t in trains:
        info = t.get("train") or {}
        no = str(info.get("number", ""))
        frm = t.get("from") or {}
        if not is_valid_train_no(no) or no in have or not frm.get("departure"):
            continue
        offset = max(int(frm.get("day", 1)) - 1, 0)
        for d in range(-5, 2):
            origin = ready.date() + timedelta(days=d)
            if not runs_on(info.get("runDays") or [], origin):
                continue
            dep = at(origin, frm["departure"], offset)
            if ready <= dep <= window_end and (no not in best or dep < best[no]):
                best[no] = dep
    return sorted(best, key=lambda n: best[n])[:max_new]