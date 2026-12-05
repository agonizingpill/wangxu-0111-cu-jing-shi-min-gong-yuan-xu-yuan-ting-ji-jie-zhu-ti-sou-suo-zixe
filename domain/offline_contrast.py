"""Compare editorial examples against the lexical baseline on one park-access snapshot."""
from hashlib import sha256
import json

from runtime.dispatch import canonical
from runtime.errors import BusinessError

from domain import park_types as data, pavilion_access, seasonal_editions, story_collection, story_recall


def checklist(conn, code):
    row = conn.execute("SELECT * FROM visitor_checklists WHERE code=?", (code,)).fetchone()
    if row is None:
        raise BusinessError("Editorial search checklist not registered",404)
    return row


def open_sheet(conn, body, _role):
    data.shape(body,{"checklist","season","title"})
    code=data.key(body["checklist"],"checklist")
    season=data.select(body["season"],"season",data.SEASONS)
    title=data.word(body["title"],"title",minimum=3)
    conn.execute("INSERT INTO visitor_checklists(code,season,title) VALUES (?,?,?)",(code,season,title))
    return dict(checklist(conn,code))


def ask(conn, body, _role):
    data.shape(body,{"checklist","ref","phrase","intended_story","expected_action"})
    book=checklist(conn,data.key(body["checklist"],"checklist"))
    if book["seal"]:
        raise BusinessError("Sealed benchmark examples are immutable")
    ref=data.key(body["ref"],"ref")
    phrase=data.word(body["phrase"],"phrase",maximum=140)
    if not data.normalized(phrase):
        raise BusinessError("Saved visitor question has no search text",422)
    kind=data.select(body["expected_action"],"expected_action",{"recommend","abstain"})
    answer=body["intended_story"]
    if kind=="recommend":
        story=story_collection.story(conn,data.key(answer,"intended_story"))
        if story["season"]!=book["season"] or story["state"]!="confirmed":
            raise BusinessError("Benchmark answer must be reviewed from the requested season")
    elif answer is not None:
        raise BusinessError("An abstention example must not endorse any story")
    conn.execute("INSERT INTO recorded_questions VALUES (?,?,?,?,?)",(book["code"],ref,phrase,answer,kind))
    return {"checklist":book["code"],"example":ref,"expectation":kind}


def examples(conn, code):
    return [dict(row) for row in conn.execute("SELECT * FROM recorded_questions WHERE checklist=? ORDER BY ref",(code,))]


def seal(conn, body, _role):
    data.shape(body,{"checklist","stamp"})
    book=checklist(conn,data.key(body["checklist"],"checklist"))
    stamp=data.key(body["stamp"],"stamp")
    rows=examples(conn,book["code"])
    if book["seal"] or len(rows)<3 or {r["expected_action"] for r in rows}!={"recommend","abstain"}:
        raise BusinessError("Seal at least three samples covering retrieval and necessary abstention")
    conn.execute("UPDATE visitor_checklists SET seal=? WHERE code=?",(stamp,book["code"]))
    return {"checklist":book["code"],"sealed":True,"count":len(rows)}


def reciprocal(hits,expected):
    return next((1/index for index,item in enumerate(hits,1) if item["story"]==expected),0)


def assess(conn, body, _role):
    data.shape(body,{"ref","edition","checklist"})
    code=data.key(body["ref"],"ref")
    edition=seasonal_editions.load(conn,data.key(body["edition"],"edition"))
    book=checklist(conn,data.key(body["checklist"],"checklist"))
    if not book["seal"] or edition["season"]!=book["season"]:
        raise BusinessError("Use a sealed independent checklist from the same season")
    rows=examples(conn,book["code"])
    old_score=new_score=0.0
    old_found=new_found=unsafe=positive=0
    snapshots=[]
    for row in rows:
        question=story_recall.Question(data.normalized(row["phrase"]),book["season"],3)
        lexical=story_recall.evaluate(conn,edition,question,baseline=True)["hits"]
        weighted=story_recall.evaluate(conn,edition,question)["hits"]
        target=row["intended_story"]
        if row["expected_action"]=="abstain":
            unsafe+=bool(weighted)
        else:
            prev,now=reciprocal(lexical,target),reciprocal(weighted,target)
            positive+=1
            old_score+=prev
            new_score+=now
            old_found+=bool(prev)
            new_found+=bool(now)
        snapshots.append({"ref":row["ref"],"expected_action":row["expected_action"],"intended_story":target,
                          "baseline":[item["story"] for item in lexical],"weighted":[item["story"] for item in weighted]})
    digest=sha256(canonical(rows).encode()).hexdigest()
    steady=seasonal_editions.fingerprint(conn,edition)
    conn.execute("INSERT INTO contrast_runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                 (code,edition["code"],book["code"],steady,digest,pavilion_access.version(conn),
                  old_found,new_found,old_score/max(1,positive),new_score/max(1,positive),unsafe,canonical(snapshots)))
    return result(conn,{"ref":code},_role)


def result(conn, body, _role):
    data.shape(body,{"ref"})
    ref=data.key(body["ref"],"ref")
    row=conn.execute("SELECT * FROM contrast_runs WHERE ref=?",(ref,)).fetchone()
    if row is None:
        raise BusinessError("Offline contrast not run",404)
    return {**dict(row),"results":json.loads(row["results"])}


def compare_reports(conn, body, _role):
    data.shape(body, {"before", "after"})
    previous=result(conn,{"ref":body["before"]},_role)
    candidate=result(conn,{"ref":body["after"]},_role)
    if previous["checklist_fingerprint"]!=candidate["checklist_fingerprint"]:
        raise BusinessError("Report changes only across the same sealed visitor sample")
    return {"baseline":previous["ref"],"candidate":candidate["ref"],
            "access_changed":previous["access_revision"]!=candidate["access_revision"],
            "weighted_hits_changed":candidate["weighted_hits"]-previous["weighted_hits"],
            "weighted_mrr_changed":round(candidate["weighted_mrr"]-previous["weighted_mrr"],8),
            "new_unexpected_fallbacks":max(0,candidate["unsafe_fallbacks"]-previous["unsafe_fallbacks"])}


def followups(conn, body, _role):
    """List the evidence the curator needs to repair before another comparison."""
    data.shape(body, {"ref"}, {"kind"})
    result_data=result(conn,{"ref":body["ref"]},_role)
    selected=body.get("kind")
    if selected is not None:
        selected=data.select(selected,"kind",{"missed_story","unsafe_suggestion"})
    result_rows=[]
    for check in result_data["results"]:
        expected=check["intended_story"]
        collection=check["weighted"]
        if check["expected_action"]=="abstain" and collection:
            kind="unsafe_suggestion"
        elif check["expected_action"]=="recommend" and expected not in collection:
            kind="missed_story"
        else:
            continue
        if selected is None or selected==kind:
            result_rows.append({"example":check["ref"],"problem":kind,"expected_story":expected,"suggested":collection,
                                "baseline_suggested":check["baseline"]})
    return {"edition":result_data["edition"],"comparison":result_data["ref"],
            "fixture_signature":result_data["checklist_fingerprint"],"requires_attention":result_rows}
