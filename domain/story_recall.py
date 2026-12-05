"""Score normalized character n-grams and use narrowly curated topic fallbacks."""
from collections import Counter
from dataclasses import dataclass
import json
import math

from runtime.errors import BusinessError

from domain import park_types as data, pavilion_access, seasonal_editions

TOPIC_CUES = {
    "wish": ("wish", "prayer", "许愿", "祈愿", "祈福"),
    "garden": ("garden", "bloom", "flower", "花", "植被"),
    "quiet": ("quiet", "calm", "read", "reading", "安静", "读书"),
    "photo": ("photo", "photograph", "camera", "拍照", "摄影"),
    "shelter": ("shelter", "rain", "shade", "躲雨", "避暑", "遮阴"),
    "festival": ("festival", "lantern", "节日", "灯会", "聚会"),
}


@dataclass(frozen=True)
class Question:
    words: str
    season: str
    limit: int

    @classmethod
    def read(cls, body, extras=()):
        data.shape(body, {"query", "season"}, {"limit", *extras})
        phrase = data.normalized(data.word(body["query"], "query", maximum=140))
        if not phrase:
            raise BusinessError("Ask with a themed visitor phrase", 422)
        return cls(phrase, data.select(body["season"], "season", data.SEASONS),
                   data.integer(body.get("limit", 6), "limit", 1, 20))


def grams(text):
    compact = data.normalized(text).replace(" ", "")
    return Counter((n, compact[i:i+n]) for n in (1,2,3) for i in range(len(compact)-n+1))


def similarity(a, b):
    weights = {1:.35, 2:1.6, 3:2.8}
    if not a or not b:
        return 0.0
    dot = sum(weights[n]*a[n,k]*b[n,k] for n,k in a.keys() & b.keys())
    left = sum(weights[n]*hits**2 for (n,_),hits in a.items())
    right = sum(weights[n]*hits**2 for (n,_),hits in b.items())
    return dot/math.sqrt(left*right)


def intents(phrase):
    lexical = set(phrase.split())
    return sorted(topic for topic, cues in TOPIC_CUES.items() if any(
        (cue in lexical if cue.isascii() else cue in phrase) for cue in cues
    ))


def terms(row):
    authored = [row["title"], *json.loads(row["alternate_terms"])]
    if row["permission"] == "excerpt":
        authored.append(row["synopsis"])
    return [data.normalized(piece) for piece in authored]


def response_item(conn, item, reason, score):
    facts = pavilion_access.latest(conn,item["pavilion"])
    location = pavilion_access.place(conn,item["pavilion"])
    return {
        "story": item["code"], "title": item["title"], "pavilion": item["pavilion"], "pavilion_name": location["name"],
        "route_hint": location["path_hint"], "topic": item["topic"], "season": item["season"],
        "source": {"ref": item["source"], "archive_desk": item["archive_desk"], "permission": item["permission"],
                   "curator_ticket": item["ticket"]},
        "excerpt": item["synopsis"] if item["permission"] == "excerpt" else None,
        "method": reason, "score": round(score,8), "pavilion_revision": facts["revision"],
    }


def evaluate(conn, edition, question, *, baseline=False):
    if edition["season"] != question.season:
        raise BusinessError("Search edition belongs to a different season")
    query = question.words
    goal = intents(query)
    query_grams = grams(query)
    options = []
    fallback_items = []
    unavailable_exact = []
    for row, is_fallback in seasonal_editions.selection(conn,edition["code"]):
        tokens = terms(row)
        exact = query in tokens
        visitor_open = pavilion_access.is_visitable(conn,row["pavilion"])
        if not visitor_open:
            if exact:
                unavailable_exact.append(row["code"])
            continue
        ranked = 1.0 if exact else max(similarity(query_grams,grams(token)) for token in tokens)
        if baseline:
            if exact:
                options.append((ranked,row))
            continue
        if len(goal)==1 and goal[0]==row["topic"] and ranked>=.14:
            ranked=min(1.0,ranked+.09)
        if ranked>=.30:
            options.append((ranked,row))
        if is_fallback and goal == [row["topic"]]:
            fallback_items.append(row)

    base = {"edition": edition["code"], "season": question.season, "intents": goal,
            "park_access_revision": pavilion_access.version(conn), "unavailable_stories": sorted(unavailable_exact)}
    old = sorted(options,key=lambda pair:(-pair[0],pair[1]["code"]))
    if unavailable_exact and (not old or old[0][0]<1):
        return {**base, "state":"unavailable", "hits":[]}
    if old:
        method = "exact_phrase" if baseline else "weighted_phrase"
        return {**base,"state":"hit","hits":[response_item(conn,row,method,score) for score,row in old[:question.limit]]}
    if not baseline and len(fallback_items)==1:
        return {**base,"state":"fallback","hits":[response_item(conn,fallback_items[0],"curated_topic",0)]}
    return {**base,"state":"no_match","hits":[]}


def public_search(conn, body, _role):
    request = Question.read(body)
    edition = seasonal_editions.active(conn,request.season)
    if edition is None:
        return {"season":request.season,"edition":None,"state":"no_edition","hits":[],"intents":intents(request.words)}
    return {**evaluate(conn,edition,request),"sealed_digest":edition["seal_fingerprint"]}


def preview(conn, body, _role):
    request = Question.read(body,extras={"edition"})
    if "edition" not in body:
        raise BusinessError("Name the draft edition before preview",422)
    edition = seasonal_editions.load(conn,data.key(body["edition"],"edition"))
    return {"preview":True,**evaluate(conn,edition,request)}


def browse_themes(conn, body, _role):
    data.shape(body, {"season"})
    season=data.select(body["season"],"season",data.SEASONS)
    current=seasonal_editions.active(conn,season)
    themes={}
    if current:
        for row, nominated in seasonal_editions.selection(conn,current["code"]):
            if not pavilion_access.is_visitable(conn,row["pavilion"]):
                continue
            slot=themes.setdefault(row["topic"], {"topic":row["topic"],"story_count":0,"fallback_count":0,"pavilions":set()})
            slot["story_count"]+=1
            slot["fallback_count"]+=int(nominated)
            slot["pavilions"].add(row["pavilion"])
    records=[{**slot,"pavilions":sorted(slot["pavilions"]),
              "can_fallback":slot["fallback_count"]==1} for _,slot in sorted(themes.items())]
    return {"season":season,"edition":current["code"] if current else None,
            "access_revision":pavilion_access.version(conn),"themes":records}
