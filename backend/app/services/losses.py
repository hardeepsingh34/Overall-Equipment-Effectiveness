"""Where planned time was lost. No database access here.

Level 1 is the 4M category of a loss, level 2 its reason.
"""

from collections.abc import Iterable

CATEGORIES = {"machine": "Machine", "material": "Material", "method": "Method", "manpower": "Manpower"}
NO_REASON = "No reason given"
NO_CATEGORY = "No category"


def category_name(category: str | None, reason: str | None) -> str:
    return NO_REASON if reason is None else CATEGORIES.get(category, NO_CATEGORY)


def waterfall(planned_sec: float, run_sec: float, performance: float | None, oee: float | None,
              losses: Iterable[tuple[str, float]]) -> list[tuple[str, float, bool]]:
    """Steps from planned time down to fully productive time, as (name, seconds, is a total).

    losses are (category name, seconds). Losses are negative. The last total divided
    by the first is the OEE. It stops at running time if Performance is not known.
    """
    sums: dict[str, float] = {}
    for name, seconds in losses:
        sums[name] = sums.get(name, 0) + seconds
    order = [*CATEGORIES.values(), NO_CATEGORY, NO_REASON]
    # Shutdowns count as lost time unless the admin turned that off for those shifts.
    sums["Shutdown"] = planned_sec - run_sec - sum(sums.values())
    steps = [("Planned time", planned_sec, True)]
    steps += [(name, -sums[name], False) for name in [*order, "Shutdown"] if sums.get(name, 0) >= 1]
    steps.append(("Running time", run_sec, True))
    if performance is not None and oee is not None:
        ideal, productive = performance * run_sec, oee * planned_sec
        steps += [("Slow running", ideal - run_sec, False), ("Rejects", productive - ideal, False),
                  ("Fully productive", productive, True)]
    return steps
