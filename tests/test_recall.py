"""Weighted visitor phrases and controlled fallbacks."""
from tests import SeasonalTest


class SearchRecallTests(SeasonalTest):
    def test_weighted_cjk_matches_extended_phrase_with_scope_and_source(self):
        full=self.ask("想看祈愿签")
        found=full["hits"][0]
        self.assertEqual(full["state"],"hit")
        self.assertEqual(found["story"],"ST-RIB")
        self.assertGreater(found["score"],.30)
        self.assertEqual(found["source"]["ref"],"ORAL-RIB")

    def test_explicit_topic_can_pick_single_curated_fallback(self):
        soft=self.ask("安静")
        self.assertEqual(soft["state"],"fallback")
        self.assertEqual(soft["intents"],["quiet"])
        self.assertEqual(soft["hits"][0]["method"],"curated_topic")
        self.assertEqual(soft["hits"][0]["pavilion"],"PAV-Q1")
        self.assertIsNone(soft["hits"][0]["excerpt"])

    def test_off_topic_prompt_does_not_get_irrelevant_fallback(self):
        fish=self.ask("税率和海关")
        self.assertEqual(fish["state"],"no_match")
        self.assertEqual(fish["hits"],[])
        self.assertEqual(fish["intents"],[])
        daily=self.call("browse-themes",{"season":"autumn"},"viewer")
        self.assertNotIn("photo",{record["topic"] for record in daily["themes"]})

    def test_closed_named_feature_cannot_fall_back_to_different_pavilion(self):
        self.draft()
        self.story(topic="photo")
        self.selection("ST-EXTRA",fallback=True)
        record=self.call("preview-story-search",{"edition":"AUT-02","season":"autumn","query":"Old ladder ivy"},"operator")
        self.assertEqual(record["unavailable_stories"],["ST-IVY"])
        self.assertEqual(record["state"],"unavailable")
        self.assertEqual(record["hits"],[])

    def test_two_curated_fallbacks_are_ambiguous_so_neither_is_promoted(self):
        self.draft()
        self.story(topic="quiet")
        self.selection("ST-EXTRA",fallback=True)
        ask=self.call("preview-story-search",{"edition":"AUT-02","season":"autumn","query":"安静"},"operator")
        self.assertEqual(ask["intents"],["quiet"])
        self.assertEqual(ask["state"],"no_match")

    def test_input_fields_reject_invalid_season_and_extra_preview(self):
        self.reject("season-search",{"season":"holiday","query":"wish"},role="viewer",status=422)
        self.reject("season-search",{"season":"autumn","query":"wish","edition":"AUT-99"},role="viewer",status=422)
        self.assertEqual(self.ask("what",season="winter")["state"],"no_edition")

    def test_two_topic_request_does_not_assume_one_unique_fallback_lane(self):
        uncertain=self.ask("安静 shade")
        self.assertEqual(uncertain["intents"],["quiet","shelter"])
        self.assertNotEqual(uncertain["state"],"fallback")
        self.assertEqual(uncertain["hits"],[])
        general=self.ask("安静")
        self.assertEqual(general["state"],"fallback")
        self.assertEqual(general["edition"],"AUT-01")
