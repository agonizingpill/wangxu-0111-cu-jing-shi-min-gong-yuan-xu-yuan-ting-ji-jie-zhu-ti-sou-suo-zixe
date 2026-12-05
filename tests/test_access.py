"""Actual park access is separate from the current story edition."""
from tests import SeasonalTest


class PavilionAccessTests(SeasonalTest):
    def test_close_pavilion_immediately_cancels_exact_hit_and_path(self):
        before = self.ask("wish ribbon")
        self.assertEqual(before["hits"][0]["pavilion"], "PAV-W1")
        self.assertIsNotNone(before["hits"][0]["route_hint"])
        self.survey("PAV-W1","closed",role="operator")
        after = self.ask("wish ribbon")
        self.assertEqual(after["edition"], before["edition"])
        self.assertEqual(after["state"], "unavailable")
        self.assertEqual(after["unavailable_stories"], ["ST-RIB"])
        self.assertEqual(after["hits"], [])
        self.assertGreater(after["park_access_revision"], before["park_access_revision"])

    def test_view_only_gate_does_not_offer_approach_directions(self):
        self.survey("PAV-Q1","view_only")
        gate = self.call("pavilion-approach", {"pavilion":"PAV-Q1"},"viewer")
        self.assertEqual(gate["permission"], "view_only")
        self.assertIsNone(gate["approach"])
        page = self.call("park-locations", {"district":"Stream Quarter"},"viewer")
        result = page["locations"][0]
        self.assertNotIn("path_hint",result)
        self.assertEqual(result["permission"], "view_only")

    def test_outdated_survey_receipt_cannot_reopen_after_duty_change(self):
        shown=self.call("pavilion-approach",{"pavilion":"PAV-W1"},"viewer")
        self.survey("PAV-W1","closed",role="operator")
        body={"pavilion":"PAV-W1","status":"open","receipt":"BACK-1","field_note":"Intended to reopen",
              "previous_revision":shown["revision"]}
        self.reject("survey-access",body,code="stale_pavilion")
        now=self.call("pavilion-approach",{"pavilion":"PAV-W1"},"viewer")
        self.assertEqual(now["permission"],"closed")
        self.assertGreater(now["revision"],shown["revision"])

    def test_only_admin_reopens_after_fresh_survey(self):
        closed=self.survey("PAV-W1","closed",role="operator")
        latest={"pavilion":"PAV-W1","status":"open","receipt":"NOW-OPEN","field_note":"Barrier has been lifted",
                "previous_revision":closed["revision"]}
        self.reject("survey-access",latest,role="operator",status=403)
        opened=self.call("survey-access",latest)
        self.assertEqual(opened["permission"],"open")
        history=self.call("pavilion-history",{"pavilion":"PAV-W1","limit":2})
        self.assertEqual([r["permission"] for r in history["surveys"]],["open","closed"])
        self.assertEqual(self.ask("wish ribbon")["hits"][0]["pavilion_revision"],opened["revision"])

    def test_unknown_field_access_never_leaks_the_route(self):
        self.call("add-pavilion", {"pavilion":"PAV-NEW","park_district":"North Quarter","name":"Low garden",
                                  "path_hint":"Beyond the unverified stile"})
        result=self.call("pavilion-approach",{"pavilion":"PAV-NEW"},"viewer")
        self.assertEqual((result["permission"],result["revision"]),("not_surveyed",0))
        self.assertIsNone(result["approach"])
        self.assertFalse(self.call("pavilion-history",{"pavilion":"PAV-NEW"})["surveys"])

    def test_old_signposted_version_requires_new_pavilion_directions(self):
        previous=self.call("pavilion-approach",{"pavilion":"PAV-W1"},"viewer")["revision"]
        self.survey("PAV-W1","closed")
        self.reject("pavilion-approach",{"pavilion":"PAV-W1","expected_revision":previous},role="viewer",code="stale_pavilion")
        current=self.call("pavilion-approach",{"pavilion":"PAV-W1"},"viewer")
        self.assertIsNone(current["approach"])

    def test_retired_visit_approval_is_in_history_but_theme_list_is_current(self):
        before=self.call("browse-themes",{"season":"autumn"},"viewer")
        self.assertIn("quiet",{row["topic"] for row in before["themes"]})
        nearest=self.call("pavilion-approach",{"pavilion":"PAV-Q1"},"viewer")
        self.survey("PAV-Q1","closed",role="operator")
        after=self.call("browse-themes",{"season":"autumn"},"viewer")
        self.assertGreater(after["access_revision"],nearest["revision"])
        self.assertNotIn("quiet",{row["topic"] for row in after["themes"]})
        original=self.call("pavilion-history",{"pavilion":"PAV-Q1"})
        self.assertEqual(original["surveys"][1]["revision"],nearest["revision"])
        self.assertEqual(original["surveys"][1]["permission"],"open")
