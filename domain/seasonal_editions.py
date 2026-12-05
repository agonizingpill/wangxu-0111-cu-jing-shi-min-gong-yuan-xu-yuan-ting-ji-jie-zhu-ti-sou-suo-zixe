"""Prepare a single signed seasonal story collection and bind its offline comparison."""
from hashlib import sha256

from runtime.dispatch import canonical
from runtime.errors import BusinessError

from domain import park_types as data, pavilion_access, story_collection


def load(conn, code):
    row = conn.execute("SELECT * FROM seasonal_editions WHERE code=?", (code,)).fetchone()
    if row is None:
        raise BusinessError("Seasonal edition not recorded", 404)
    return row


def active(conn, season):
    return conn.execute("SELECT * FROM seasonal_editions WHERE season=? AND state='current'", (season,)).fetchone()


def add(conn, body, _role):
    data.shape(body, {"edition", "season", "predecessor"})
    key = data.key(body["edition"], "edition")
    requested = data.select(body["season"], "season", data.SEASONS)
    before = data.key(body["predecessor"], "predecessor") if body["predecessor"] is not None else None
    published = active(conn, requested)
    if before != (published["code"] if published else None):
        raise BusinessError("A seasonal revision must extend that season's current edition")
    conn.execute("INSERT INTO seasonal_editions(code,season,predecessor,state) VALUES (?,?,?,'draft')",
                 (key,requested,before))
    if before is not None:
        conn.execute("INSERT INTO edition_selections SELECT ?,story,fallback FROM edition_selections WHERE edition=?",
                     (key,before))
    return dict(load(conn,key))


def select(conn, body, _role):
    data.shape(body, {"edition", "story", "operation"}, {"fallback"})
    code = data.key(body["edition"], "edition")
    ref = data.key(body["story"], "story")
    act = data.select(body["operation"], "operation", {"include", "remove"})
    entry = load(conn, code)
    if entry["state"] != "draft":
        raise BusinessError("The signed seasonal selection cannot be edited")
    item = story_collection.story(conn, ref)
    if act == "remove":
        conn.execute("DELETE FROM edition_selections WHERE edition=? AND story=?", (code,ref))
    else:
        marker = body.get("fallback", False)
        if type(marker) is not bool:
            raise BusinessError("Fallback selection requires an explicit boolean", 422)
        if item["state"] != "confirmed" or item["season"] != entry["season"]:
            raise BusinessError("Only a curator-confirmed story from this edition's season can appear")
        conn.execute(
            "INSERT INTO edition_selections(edition,story,fallback) VALUES (?,?,?) "
            "ON CONFLICT(edition,story) DO UPDATE SET fallback=excluded.fallback", (code,ref,int(marker)),
        )
    return examine(conn, {"edition": code}, _role)


def selection(conn, code):
    rows = conn.execute("SELECT story,fallback FROM edition_selections WHERE edition=? ORDER BY story", (code,)).fetchall()
    return [(story_collection.story(conn,row["story"]), bool(row["fallback"])) for row in rows]


def fingerprint(conn, edition):
    choices = [
        {"story": row["code"], "source": row["source"], "review": row["ticket"], "fallback": fallback}
        for row, fallback in selection(conn,edition["code"])
    ]
    payload = {"edition": edition["code"], "season": edition["season"], "predecessor": edition["predecessor"],
               "choices": choices}
    return sha256(canonical(payload).encode()).hexdigest()


def examine(conn, body, _role):
    data.shape(body, {"edition"})
    edition = load(conn,data.key(body["edition"], "edition"))
    return {
        "edition": dict(edition), "content_digest": fingerprint(conn,edition),
        "stories": [{**story_collection.describe(item), "is_fallback": fallback,
                     "currently_visitable": pavilion_access.is_visitable(conn,item["pavilion"])}
                    for item,fallback in selection(conn,edition["code"])],
    }


def publish(conn, body, _role):
    data.shape(body, {"edition", "comparison", "label_receipt"})
    edition = load(conn,data.key(body["edition"], "edition"))
    proof = data.key(body["comparison"], "comparison")
    stamp = data.key(body["label_receipt"], "label_receipt")
    now = active(conn,edition["season"])
    if edition["state"] != "draft" or edition["predecessor"] != (now["code"] if now else None):
        raise BusinessError("Edition is already signed or has an outdated seasonal predecessor")
    rows = selection(conn,edition["code"])
    if not rows:
        raise BusinessError("Approve at least one published story")
    held = [row["code"] for row, fallback in rows if fallback and not pavilion_access.is_visitable(conn,row["pavilion"])]
    if held:
        raise BusinessError("A fallback card must point to an independently open pavilion: " + ", ".join(held))
    trial = conn.execute("SELECT * FROM contrast_runs WHERE ref=?", (proof,)).fetchone()
    fresh = (
        trial and trial["edition"] == edition["code"] and trial["edition_fingerprint"] == fingerprint(conn,edition)
        and trial["access_revision"] == pavilion_access.version(conn)
    )
    if not fresh:
        raise BusinessError("Rerun offline comparison after editing stories or surveying new pavilion access",
                            code="stale_comparison")
    if trial["weighted_hits"] < max(1,trial["lexical_hits"]) or trial["weighted_mrr"] < trial["lexical_mrr"] or trial["unsafe_fallbacks"]:
        raise BusinessError("Offline examples do not support the proposed lookup or its fallback policy")
    if now:
        conn.execute("UPDATE seasonal_editions SET state='previous' WHERE code=?", (now["code"],))
    conn.execute(
        "UPDATE seasonal_editions SET state='current',marker=?,seal_fingerprint=?,signed_benchmark=? WHERE code=?",
        (stamp,trial["edition_fingerprint"],proof,edition["code"]),
    )
    return examine(conn,{"edition":edition["code"]},_role)


def registry(conn, body, _role):
    data.shape(body, {"season"})
    season = data.select(body["season"], "season", data.SEASONS)
    rows = conn.execute(
        "SELECT code,predecessor,state,marker,signed_benchmark,seal_fingerprint FROM seasonal_editions "
        "WHERE season=? ORDER BY rowid DESC", (season,),
    ).fetchall()
    active = [entry["code"] for entry in rows if entry["state"]=="current"]
    return {"season":season,"current":active[0] if active else None,"editions":[dict(entry) for entry in rows]}
