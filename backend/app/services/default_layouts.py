"""Starting layouts for the LED screens.

A layout is a grid with components placed on it:
    {"columns": 24, "rows": 14, "components": [{"id", "type", "x", "y", "w", "h", "props"}]}
"machine" in props is a PLC id, or None for the machine the screen belongs to.
"""

COLUMNS = 24
# Colour by value: the first limit above the value wins, "above" is used otherwise.
OEE_COLOURS = {"limits": [[0.6, "red"], [0.85, "yellow"]], "above": "green"}


def _layout(rows: int, components: list[tuple]) -> dict:
    return {"columns": COLUMNS, "rows": rows, "components": [
        {"id": f"c{n}", "type": kind, "x": x, "y": y, "w": w, "h": h, "props": props}
        for n, (kind, x, y, w, h, props) in enumerate(components, 1)]}


def machine_layout() -> dict:
    m = {"machine": None}
    return _layout(14, [
        ("name", 0, 0, 12, 2, m),
        ("shift", 12, 0, 7, 2, {}),
        ("clock", 19, 0, 5, 2, {}),
        ("status", 0, 2, 13, 4, m),
        ("value", 13, 2, 11, 4, {**m, "field": "oee", "label": "OEE", "colours": OEE_COLOURS}),
        ("meter", 0, 6, 8, 2, {**m, "field": "availability", "label": "Availability"}),
        ("meter", 8, 6, 8, 2, {**m, "field": "performance", "label": "Performance"}),
        ("meter", 16, 6, 8, 2, {**m, "field": "quality", "label": "Quality"}),
        ("value", 0, 8, 5, 4, {**m, "field": "total", "label": "Total"}),
        ("value", 5, 8, 5, 4, {**m, "field": "good", "label": "Good"}),
        ("value", 10, 8, 4, 4, {**m, "field": "rejected", "label": "Rejected"}),
        ("reasons", 14, 8, 10, 4, {**m, "kind": "reject", "label": "Reject reasons"}),
        ("timeline", 0, 12, 24, 2, m),
    ])


def overview_layout(plc_ids: list[int]) -> dict:
    """Machines side by side, at most four in a row."""
    header = [("text", 0, 0, 12, 2, {"text": "All machines"}), ("shift", 12, 0, 7, 2, {}),
              ("clock", 19, 0, 5, 2, {})]
    per_row = min(4, max(1, len(plc_ids)))
    width = COLUMNS // per_row
    parts = []
    for index, plc_id in enumerate(plc_ids):
        x, y, m = index % per_row * width, 2 + index // per_row * 12, {"machine": plc_id}
        parts += [
            ("name", x, y, width, 1, m),
            ("status", x, y + 1, width, 3, m),
            ("value", x, y + 4, width, 3, {**m, "field": "oee", "label": "OEE", "colours": OEE_COLOURS}),
            ("meter", x, y + 7, width, 1, {**m, "field": "availability", "label": "Availability"}),
            ("meter", x, y + 8, width, 1, {**m, "field": "performance", "label": "Performance"}),
            ("meter", x, y + 9, width, 1, {**m, "field": "quality", "label": "Quality"}),
            ("value", x, y + 10, width // 2, 2, {**m, "field": "good", "label": "Good"}),
            ("value", x + width // 2, y + 10, width - width // 2, 2, {**m, "field": "rejected", "label": "Rejected"}),
        ]
    rows = 2 + 12 * max(1, -(-len(plc_ids) // per_row))
    return _layout(rows, header + parts)
