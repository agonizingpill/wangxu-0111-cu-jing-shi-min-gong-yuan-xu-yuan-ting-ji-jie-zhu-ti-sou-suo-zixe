"""Track independently surveyed pavilion approaches instead of relying on story placement."""
from runtime.errors import BusinessError

from domain import park_types as data


def place(conn, code):
    result = conn.execute("SELECT * FROM pavilions WHERE code=?", (code,)).fetchone()
    if result is None:
        raise BusinessError("Pavilion not on the park register", 404)
    return result


def register(conn, body, _role):
    data.shape(body, {"pavilion", "park_district", "name", "path_hint"})
    code = data.key(body["pavilion"], "pavilion")
    district = data.word(body["park_district"], "park_district", minimum=2, maximum=60)
    title = data.word(body["name"], "name", minimum=2, maximum=60)
    hint = data.word(body["path_hint"], "path_hint", minimum=4)
    conn.execute("INSERT INTO pavilions VALUES (?,?,?,?)", (code, district, title, hint))
    return dict(place(conn, code))


def latest(conn, code):
    return conn.execute("SELECT * FROM pavilion_access WHERE pavilion=? ORDER BY revision DESC LIMIT 1",
                        (code,)).fetchone()


def version(conn):
    return conn.execute("SELECT coalesce(max(revision),0) FROM pavilion_access").fetchone()[0]


def permission(conn, body, role):
    data.shape(body, {"pavilion", "status", "receipt", "field_note", "previous_revision"})
    site = data.key(body["pavilion"], "pavilion")
    place(conn, site)
    previous = latest(conn, site)
    anchor = data.integer(body["previous_revision"], "previous_revision", 0, 10_000_000)
    if anchor != (previous["revision"] if previous else 0):
        raise BusinessError("Pavilion has a newer park visitor approval", code="stale_pavilion")
    state = data.select(body["status"], "status", set(data.Access))
    if state == data.Access.open and role != "admin":
        raise BusinessError("Curatorial sign-off is needed before reopening a pavilion", 403)
    slip = data.key(body["receipt"], "receipt")
    note = data.word(body["field_note"], "field_note", minimum=5)
    conn.execute(
        "INSERT INTO pavilion_access(pavilion,permission,receipt,field_note,recorded_by) VALUES (?,?,?,?,?)",
        (site, state, slip, note, role),
    )
    return dict(latest(conn, site))


def is_visitable(conn, code):
    row = latest(conn, code)
    return bool(row and row["permission"] == data.Access.open)


def visitor_rows(conn, district=None):
    return [
        dict(row) for row in conn.execute(
            "SELECT p.*,x.permission,x.revision FROM pavilions p "
            "LEFT JOIN pavilion_access x ON x.pavilion=p.code AND x.revision=("
            "SELECT max(k.revision) FROM pavilion_access k WHERE k.pavilion=p.code) "
            "WHERE (? IS NULL OR p.park_district=?) ORDER BY p.park_district,p.code",
            (district, district),
        )
    ]


def access_view(conn, body, _role):
    data.shape(body, set(), {"district"})
    district = data.word(body["district"], "district", maximum=60) if "district" in body else None
    options = []
    for row in visitor_rows(conn, district):
        current = row["permission"] if row["permission"] is not None else "not_surveyed"
        result = {"pavilion": row["code"], "district": row["park_district"], "name": row["name"],
                  "permission": current, "revision": row["revision"]}
        if current == "open":
            result["path_hint"] = row["path_hint"]
        options.append(result)
    return {"access_revision": version(conn), "locations": options}


def records(conn, body, _role):
    data.shape(body, {"pavilion"}, {"limit"})
    code = data.key(body["pavilion"], "pavilion")
    pavilion = place(conn, code)
    cap = data.integer(body.get("limit", 30), "limit", 1, 100)
    checkpoints = conn.execute(
        "SELECT * FROM pavilion_access WHERE pavilion=? ORDER BY revision DESC LIMIT ?", (code, cap),
    ).fetchall()
    return {"pavilion": dict(pavilion), "surveys": [dict(row) for row in checkpoints]}


def approach(conn, body, _role):
    """Show only examined public approaches and fail requests pinned to old signage."""
    data.shape(body, {"pavilion"}, {"expected_revision"})
    code = data.key(body["pavilion"], "pavilion")
    site = place(conn, code)
    state = latest(conn, code)
    revision = state["revision"] if state else 0
    if "expected_revision" in body:
        supplied = data.integer(body["expected_revision"], "expected_revision", 0, 10_000_000)
        if supplied != revision:
            raise BusinessError("The public approach changed since the old map was printed", code="stale_pavilion")
    visible = state and state["permission"] == data.Access.open
    return {"pavilion": code, "name": site["name"], "revision": revision,
            "permission": state["permission"] if state else "not_surveyed",
            "approach": site["path_hint"] if visible else None}
