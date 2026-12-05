"""Cutover occurs only for a current, evaluated seasonal selection."""
from tests import SeasonalTest


class SeasonIssueTests(SeasonalTest):
    def test_new_seasonal_edition_pins_successor_and_retires_old(self):
        self.draft()
        self.story()
        self.selection("ST-EXTRA")
        self.assertEqual(self.ask("clay art")["state"],"no_match")
        inspected=self.call("inspect-season",{"edition":"AUT-02"})
        result=self.fit()
        self.assertEqual(inspected["content_digest"],result["edition_fingerprint"])
        confirmed=self.release()
        self.assertEqual(confirmed["edition"]["state"],"current")
        self.assertEqual(self.ask("clay art")["hits"][0]["story"],"ST-EXTRA")
        self.assertEqual(self.call("list-season-editions",{"season":"autumn"})["editions"][1]["state"],"previous")

    def test_foreign_season_cannot_poison_current_curated_selection(self):
        self.story(season="summer")
        self.draft()
        error=self.reject("select-story",{"edition":"AUT-02","story":"ST-EXTRA","operation":"include"},role="operator")
        self.assertIn("season",error)
        visible=self.ask("clay art",season="summer")
        self.assertEqual(visible["state"],"no_edition")

    def test_only_park_open_fallback_cards_are_signable(self):
        self.draft()
        self.selection("ST-IVY",fallback=True)
        self.fit()
        self.reject("release-season",{"edition":"AUT-02","comparison":"COMPARE-2","label_receipt":"SIGN-STOP"})
        desk=self.call("inspect-season",{"edition":"AUT-02"})
        self.assertFalse(next(x for x in desk["stories"] if x["story"]=="ST-IVY")["currently_visitable"])
        self.assertEqual(self.ask("wish ribbon")["edition"],"AUT-01")

    def test_draft_content_changing_after_offline_compare_invalidates_cutover(self):
        self.draft()
        initial=self.fit()
        self.story()
        self.selection("ST-EXTRA")
        self.reject("release-season",{"edition":"AUT-02","comparison":initial["ref"],"label_receipt":"SIGN-02"},
                    code="stale_comparison")
        after=self.fit(ref="COMPARE-3")
        self.assertNotEqual(after["edition_fingerprint"],initial["edition_fingerprint"])
        self.assertEqual(self.release(proof="COMPARE-3")["edition"]["state"],"current")

    def test_closed_site_after_comparison_expires_evidence(self):
        self.draft()
        self.fit()
        self.survey("PAV-W1","closed",role="operator")
        self.reject("release-season",{"edition":"AUT-02","comparison":"COMPARE-2","label_receipt":"SIGN-02"},
                    code="stale_comparison")
        self.assertEqual(self.ask("wish ribbon")["state"],"unavailable")
        self.assertEqual(self.ask("wish ribbon")["edition"],"AUT-01")

    def test_parallel_candidate_no_longer_extends_current_issue(self):
        self.draft("AUT-02")
        self.draft("AUT-03")
        self.fit("AUT-02","COMPARE-2")
        self.fit("AUT-03","COMPARE-3")
        self.release("AUT-02","COMPARE-2")
        self.reject("release-season",{"edition":"AUT-03","comparison":"COMPARE-3","label_receipt":"SIGN-03"})
        current=self.call("list-season-editions",{"season":"autumn"})["current"]
        self.assertEqual(current,"AUT-02")

    def test_opening_a_new_season_keeps_previous_season_search_current(self):
        self.story(code="ST-SUMMER",season="summer",alternate_terms=["Summer Camellia","夏日山茶"])
        self.draft("SUM-01",season="summer",before=None)
        self.selection("ST-SUMMER",code="SUM-01")
        self.call("open-checklist",{"checklist":"SUM-FIELD","season":"summer","title":"Summer path notes"},"operator")
        for ref, phrase, expected in (("SUM-Q1","Summer Camellia","ST-SUMMER"),("SUM-Q2","夏日山茶","ST-SUMMER"),
                                       ("SUM-Q3","steel furnace",None)):
            payload={"checklist":"SUM-FIELD","ref":ref,"phrase":phrase,"intended_story":expected,
                     "expected_action":"recommend" if expected else "abstain"}
            self.call("add-visitor-example",payload,"operator")
        self.call("seal-checklist",{"checklist":"SUM-FIELD","stamp":"SUM-STAMP"})
        self.fit("SUM-01","SUM-EVAL","SUM-FIELD")
        self.release("SUM-01","SUM-EVAL")
        current=self.ask("Summer Camellia",season="summer")
        self.assertEqual(current["hits"][0]["story"],"ST-SUMMER")
        self.assertEqual(current["edition"],"SUM-01")
        self.assertEqual(self.ask("wish ribbon")["edition"],"AUT-01")
