"""Collect curator-approved seasonal stories with a visible source allowance."""
import json

from runtime.errors import BusinessError

from domain import park_types as data, pavilion_access


def source(conn, ref):
    row = conn.execute("SELECT * FROM story_sources WHERE ref=?", (ref,)).fetchone()
    if row is None:
        raise BusinessError("Story source not registered at the public archive desk", 404)
    return row


def register_source(conn, body, _role):
    data.shape(body, {"ref", "archive_desk", "permission", "source_summary"})
    ref = data.key(body["ref"], "ref")
    desk = data.word(body["archive_desk"], "archive_desk", minimum=3)
    permit = data.select(body["permission"], "permission", {"excerpt", "citation_only"})
    summary = data.word(body["source_summary"], "source_summary", minimum=5, maximum=220)
    conn.execute("INSERT INTO story_sources VALUES (?,?,?,?)", (ref, desk, permit, summary))
    return dict(source(conn, ref))


def story(conn, code):
    row = conn.execute(
        "SELECT s.*,r.state,r.ticket,a.archive_desk,a.permission,a.source_summary "
        "FROM pavilion_stories s JOIN story_sources a ON s.source=a.ref "
        "LEFT JOIN story_edits_review r ON r.story=s.code WHERE s.code=?", (code,),
    ).fetchone()
    if row is None:
        raise BusinessError("Seasonal story not recorded", 404)
    return row


def register(conn, body, role):
    data.shape(body, {"story", "pavilion", "title", "synopsis", "season", "topic", "source", "alternate_terms"})
    code = data.key(body["story"], "story")
    pavilion = data.key(body["pavilion"], "pavilion")
    pavilion_access.place(conn, pavilion)
    title = data.word(body["title"], "title", minimum=2, maximum=100)
    synopsis = data.word(body["synopsis"], "synopsis", minimum=5, maximum=320)
    season = data.select(body["season"], "season", data.SEASONS)
    topic = data.select(body["topic"], "topic", data.TOPICS)
    ref = data.key(body["source"], "source")
    source(conn, ref)
    tokens = body["alternate_terms"]
    if not isinstance(tokens, list) or not 1 <= len(tokens) <= 10:
        raise BusinessError("Supply one through ten annotated story phrases", 422)
    terms = [data.word(term, "alternate_terms", maximum=35) for term in tokens]
    keys = {data.normalized(term) for term in terms}
    if not all(keys) or len(keys) != len(terms):
        raise BusinessError("Keep distinct annotated phrases after Unicode normalization")
    conn.execute("INSERT INTO pavilion_stories VALUES (?,?,?,?,?,?,?,?,?)",
                 (code,pavilion,title,synopsis,season,topic,ref,json.dumps(terms,ensure_ascii=False),role))
    return describe(story(conn, code))


def describe(row):
    return {
        "story": row["code"], "title": row["title"], "season": row["season"], "topic": row["topic"],
        "pavilion": row["pavilion"], "state": row["state"], "source": row["source"], "proof": row["ticket"],
        "terms": json.loads(row["alternate_terms"]), "source_permission": row["permission"],
    }


def review(conn, body, role):
    data.shape(body, {"story", "decision", "ticket", "review_note"})
    code = data.key(body["story"], "story")
    note = data.word(body["review_note"], "review_note", minimum=5)
    state = data.select(body["decision"], "decision", {"confirmed", "declined"})
    row = story(conn, code)
    if row["editor"] == role or row["state"] is not None:
        raise BusinessError("A separate desk may adjudicate each story only once")
    slip = data.key(body["ticket"], "ticket")
    conn.execute("INSERT INTO story_edits_review VALUES (?,?,?,?,?)", (code,state,slip,note,role))
    return describe(story(conn, code))


def editorial_desk(conn, body, _role):
    data.shape(body, {"season"})
    season = data.select(body["season"], "season", data.SEASONS)
    result = conn.execute("SELECT code FROM pavilion_stories WHERE season=? ORDER BY code", (season,)).fetchall()
    items = [describe(story(conn, row["code"])) for row in result]
    return {"season": season, "stories": items, "unchecked": sum(record["state"] is None for record in items)}


def provenance(conn, body, _role):
    """Inspect which reviewed stories rely on a catalogue source."""
    data.shape(body, {"source"}, {"season"})
    record = source(conn, data.key(body["source"], "source"))
    season = body.get("season")
    if season is not None:
        season = data.select(season, "season", data.SEASONS)
    uses = conn.execute(
        "SELECT s.code,s.title,s.season,s.pavilion,r.state,r.ticket FROM pavilion_stories s "
        "LEFT JOIN story_edits_review r ON r.story=s.code WHERE s.source=? AND (? IS NULL OR s.season=?) "
        "ORDER BY s.season,s.code", (record["ref"],season,season),
    ).fetchall()
    return {"source":dict(record), "stories":[dict(item) for item in uses],
            "confirmed_uses":sum(item["state"]=="confirmed" for item in uses)}


def source_register(conn, body, _role):
    data.shape(body, set(), {"permission"})
    permission = body.get("permission")
    if permission is not None:
        permission = data.select(permission, "permission", {"excerpt","citation_only"})
    titles = conn.execute(
        "SELECT a.ref,a.archive_desk,a.permission,count(p.code) AS uses FROM story_sources a "
        "LEFT JOIN pavilion_stories p ON p.source=a.ref WHERE (? IS NULL OR a.permission=?) "
        "GROUP BY a.ref ORDER BY a.archive_desk,a.ref", (permission,permission),
    ).fetchall()
    return {"sources":[dict(entry) for entry in titles]}
