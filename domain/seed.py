"""Initial visitor examples for a synthetic autumn pavilion collection."""
from runtime.errors import BusinessError
from domain import offline_contrast, pavilion_access, seasonal_editions, story_collection, story_recall

SEASON = "autumn"
BASE = "AUT-01"
SHEET = "WALK-CHECK"
QUESTION = {"query": "想看祈愿签", "season": SEASON}


def pavilions(conn):
    rows = [
        ("PAV-W1", "Maple Quarter", "祈愿亭", "Entrance by the willow map", "open"),
        ("PAV-Q1", "Stream Quarter", "水阶亭", "Path around the painted railing", "open"),
        ("PAV-F1", "Maple Quarter", "藤廊亭", "East stairs from the lake", "closed"),
    ]
    for code, district, label, hint, access in rows:
        pavilion_access.register(conn,{"pavilion":code,"park_district":district,"name":label,"path_hint":hint},"admin")
        set_access(conn, code, access, f"WALK-{code}")


def set_access(conn, code, access, ticket):
    last=pavilion_access.latest(conn,code)
    return pavilion_access.permission(conn,{"pavilion":code,"status":access,"receipt":ticket,
                                            "field_note":"Park path and protective railing witnessed",
                                            "previous_revision":last["revision"] if last else 0},"admin")


def story_cards(conn):
    for code, authorization, text in (
        ("ORAL-RIB", "excerpt", "Community oral recollection published for the seasonal archive"),
        ("BOOK-REF", "citation_only", "Reference ticket grants name and provenance only"),
        ("OLD-ALB", "excerpt", "Recovered open park landscape album"),
    ):
        story_collection.register_source(conn,{"ref":code,"archive_desk":"Park reading archive",
                                               "permission":authorization,"source_summary":text},"admin")
    for code,location,title,synopsis,topic,source,words in (
        ("ST-RIB","PAV-W1","祈愿签旧闻","竹笺记下桂岭秋天的祈愿签","wish","ORAL-RIB",["祈愿签","wish ribbon"]),
        ("ST-READ","PAV-Q1","水阶书影","Private reading turns in the former stream hut","quiet","BOOK-REF",["水边翻页","water steps"]),
        ("ST-IVY","PAV-F1","Old ladder ivy","Archive picture of an unused pavilion","photo","OLD-ALB",["藤廊旧照","ladder ivy"]),
    ):
        story_collection.register(conn,{"story":code,"pavilion":location,"title":title,"synopsis":synopsis,
                                         "season":SEASON,"topic":topic,"source":source,"alternate_terms":words},"operator")
        story_collection.review(conn,{"story":code,"decision":"confirmed","ticket":f"CHECK-{code}",
                                       "review_note":"Cataloguer matched recollection and permissions"},"admin")


def test_book(conn):
    offline_contrast.open_sheet(conn,{"checklist":SHEET,"season":SEASON,"title":"Autumn walking interviews"},"operator")
    for ref,label,target,mode in (
        ("ASK-1","wish ribbon","ST-RIB","recommend"),
        ("ASK-2","想看祈愿签","ST-RIB","recommend"),
        ("ASK-3","安静","ST-READ","recommend"),
        ("ASK-4","旧城税率",None,"abstain"),
        ("ASK-5","Old ladder ivy",None,"abstain"),
    ):
        offline_contrast.ask(conn,{"checklist":SHEET,"ref":ref,"phrase":label,"intended_story":target,
                                   "expected_action":mode},"operator")
    offline_contrast.seal(conn,{"checklist":SHEET,"stamp":"STAMP-WALK"},"admin")


def compare(conn, edition, ref):
    return offline_contrast.assess(conn,{"ref":ref,"edition":edition,"checklist":SHEET},"operator")


def seed(conn):
    if not conn.execute("SELECT 1 FROM seasonal_editions WHERE code=?",(BASE,)).fetchone():
        pavilions(conn)
        story_cards(conn)
        test_book(conn)
        seasonal_editions.add(conn,{"edition":BASE,"season":SEASON,"predecessor":None},"admin")
        for code,fallback in (("ST-RIB",False),("ST-READ",True),("ST-IVY",False)):
            seasonal_editions.select(conn,{"edition":BASE,"story":code,"operation":"include","fallback":fallback},"operator")
        compare(conn,BASE,"RUN-01")
        seasonal_editions.publish(conn,{"edition":BASE,"comparison":"RUN-01","label_receipt":"STICK-01"},"admin")
    return {"initial_autumn":BASE}


def demo(conn):
    choice=story_recall.public_search(conn,QUESTION,"viewer")
    fallback=story_recall.public_search(conn,{"query":"安静","season":SEASON},"viewer")
    proof=offline_contrast.result(conn,{"ref":"RUN-01"},"operator")
    seasonal_editions.add(conn,{"edition":"AUT-02","season":SEASON,"predecessor":BASE},"admin")
    compare(conn,"AUT-02","RUN-02")
    set_access(conn,"PAV-W1","closed","CLOSE-AUT-W")
    down=story_recall.public_search(conn,{"query":"wish ribbon","season":SEASON},"viewer")
    try:
        seasonal_editions.publish(conn,{"edition":"AUT-02","comparison":"RUN-02","label_receipt":"STICK-02"},"admin")
    except BusinessError as rejected:
        expired=rejected.code
    else:
        raise RuntimeError("Previous access evidence was incorrectly accepted")
    return {"story":choice["hits"][0]["story"],"quote_source":choice["hits"][0]["source"],
            "curated_fallback":fallback["state"],"weighted_hits":proof["weighted_hits"],
            "baseline_hits":proof["lexical_hits"],"closed_gate_query":down["state"],"publish_rejected":expired}
