"""Order of an effect's controls: a list of rows, each row a list of parameter keys (at most 3 side by side). No Qt here."""
MAX_PER_ROW = 3


def arrange(keys, ui):
    """The saved rows, without keys that are gone; new keys get a row of their own at the end."""
    left, rows = list(keys), []
    for r in ui if isinstance(ui, list) else []:
        row = []
        for k in r if isinstance(r, list) else []:
            if k in left and len(row) < MAX_PER_ROW: left.remove(k); row.append(k)
        if row: rows.append(row)
    return rows + [[k] for k in left]


def move(rows, key, target, where):
    """where: "left" / "right" (same row as target) or "above" / "below" (a row of its own)."""
    if key == target: return rows
    new = [[k for k in r if k != key] for r in rows]; new = [r for r in new if r]
    i = next((i for i, r in enumerate(new) if target in r), None)
    if i is None: return rows
    if where in ("left", "right"):
        if len(new[i]) >= MAX_PER_ROW: return rows
        new[i].insert(new[i].index(target) + (where == "right"), key)
    else: new.insert(i + (where == "below"), [key])
    return new
