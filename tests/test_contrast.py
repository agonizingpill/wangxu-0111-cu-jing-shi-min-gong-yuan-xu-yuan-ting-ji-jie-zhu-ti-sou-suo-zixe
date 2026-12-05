"""Frozen samples and candidate-specific contrasts verify lookup behaviour."""
from tests import SeasonalTest


class OfflineTests(SeasonalTest):
    def test_corpus_comparison_measures_recall_and_rrf_free_lexical_baseline(self):
        survey=self.call("read-comparison",{"ref":"RUN-01"},"operator")
        self.assertEqual(survey["lexical_hits"],1)
        self.assertEqual(survey["weighted_hits"],3)
        self.assertGreater(survey["weighted_mrr"],survey["lexical_mrr"])
        self.assertEqual(survey["unsafe_fallbacks"],0)
        self.assertEqual(survey["results"][-1]["expected_action"],"abstain")

    def test_benchmark_from_other_season_cannot_reuse_autumn_prompts(self):
        self.call("open-checklist",{"checklist":"SUMMER-Q","season":"summer","title":"Peak sunshine"},"operator")
        body={"checklist":"SUMMER-Q","ref":"QUESTION-2","phrase":"water steps","expected_action":"recommend",
              "intended_story":"ST-READ"}
        self.reject("add-visitor-example",body,role="operator")
        self.reject("compare-lookup",{"ref":"NOMATCH-12","edition":"AUT-01","checklist":"SUMMER-Q"},role="operator")

    def test_sealed_questions_cannot_be_tweaked_for_preferred_edition(self):
        body={"checklist":"WALK-CHECK","ref":"SIDE-DELTA","phrase":"different words","expected_action":"abstain",
              "intended_story":None}
        self.reject("add-visitor-example",body,role="operator")
        first=self.call("read-comparison",{"ref":"RUN-01"})
        self.draft()
        unchanged=self.fit()
        delta=self.call("compare-reports",{"before":"RUN-01","after":"COMPARE-2"})
        self.assertEqual(first["checklist_fingerprint"],unchanged["checklist_fingerprint"])
        self.assertEqual(delta["weighted_hits_changed"],0)

    def test_bad_fallback_offline_hold_is_counted_and_rejects_release(self):
        self.call("open-checklist",{"checklist":"CUSTOM","season":"autumn","title":"Intentionally broad checks"},"operator")
        for ref, phrase, intended in (("QA-ONE","wish ribbon","ST-RIB"),("QA-TWO","安静",None),("QA-THREE","税率",None)):
            self.call("add-visitor-example",{"checklist":"CUSTOM","ref":ref,"phrase":phrase,
                      "expected_action":"recommend" if intended else "abstain","intended_story":intended},"operator")
        self.call("seal-checklist",{"checklist":"CUSTOM","stamp":"CUSTOM-SEAL"})
        self.draft()
        evidence=self.fit(checklist="CUSTOM")
        self.assertEqual(evidence["unsafe_fallbacks"],1)
        self.reject("release-season",{"edition":"AUT-02","comparison":"COMPARE-2","label_receipt":"STOP-LABEL"})
        self.assertEqual(self.ask("wish ribbon")["edition"],"AUT-01")

    def test_rerunning_after_access_loss_changes_measurement_fingerprint(self):
        self.draft()
        initial=self.fit()
        self.survey("PAV-W1","closed",role="operator")
        revised=self.fit(ref="COMPARE-NEW")
        self.assertGreater(revised["access_revision"],initial["access_revision"])
        change=self.call("compare-reports",{"before":"COMPARE-2","after":"COMPARE-NEW"})
        self.assertTrue(change["access_changed"])
        self.assertEqual(change["weighted_hits_changed"],-2)

    def test_unsealed_one_sided_collection_cannot_be_used_as_checklist(self):
        self.call("open-checklist",{"checklist":"ONE-ONLY","season":"autumn","title":"Early notes"},"operator")
        self.call("add-visitor-example",{"checklist":"ONE-ONLY","ref":"FIRST","phrase":"wish ribbon",
                  "expected_action":"recommend","intended_story":"ST-RIB"},"operator")
        self.reject("seal-checklist",{"checklist":"ONE-ONLY","stamp":"STAMP-SHORT"})
        self.reject("compare-lookup",{"ref":"FAKE-01","edition":"AUT-01","checklist":"ONE-ONLY"},role="operator")

    def test_curator_guidance_distinguishes_misses_from_unsafe_fallbacks(self):
        base=self.call("comparison-followups",{"ref":"RUN-01"},"operator")
        self.assertEqual(base["requires_attention"],[])
        self.draft()
        self.selection("ST-RIB",action="remove")
        table=self.fit()
        needs=self.call("comparison-followups",{"ref":table["ref"],"kind":"missed_story"},"operator")
        self.assertEqual(needs["edition"],"AUT-02")
        self.assertEqual(needs["fixture_signature"],table["checklist_fingerprint"])
        self.assertEqual([row["example"] for row in needs["requires_attention"]],["ASK-1","ASK-2"])
        self.assertTrue(all(row["expected_story"]=="ST-RIB" for row in needs["requires_attention"]))
        audit=self.call("comparison-followups",{"ref":table["ref"],"kind":"unsafe_suggestion"},"operator")
        self.assertEqual(audit["requires_attention"],[])
        self.reject("comparison-followups",{"ref":table["ref"]},role="viewer",status=403)

    def test_compare_reports_cannot_equate_different_question_sets(self):
        self.call("open-checklist",{"checklist":"CHANGED-SHEET","season":"autumn","title":"Different questionnaire"},"operator")
        for ref, phrase, target in (("SAMPLE-A","wish ribbon","ST-RIB"),("SAMPLE-B","water steps","ST-READ"),
                                    ("SAMPLE-C","industrial ore",None)):
            self.call("add-visitor-example",{"checklist":"CHANGED-SHEET","ref":ref,"phrase":phrase,
                      "intended_story":target,"expected_action":"recommend" if target else "abstain"},"operator")
        self.call("seal-checklist",{"checklist":"CHANGED-SHEET","stamp":"DIFFERENT-SEAL"})
        self.draft()
        self.fit(checklist="CHANGED-SHEET")
        self.reject("compare-reports",{"before":"RUN-01","after":"COMPARE-2"},role="operator")
        self.assertNotEqual(
            self.call("read-comparison",{"ref":"RUN-01"})["checklist_fingerprint"],
            self.call("read-comparison",{"ref":"COMPARE-2"})["checklist_fingerprint"],
        )
