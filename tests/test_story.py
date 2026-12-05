"""Verify story source, curator workflow and scoped editorial provenance."""
from tests import SeasonalTest


class StoryCollectionTests(SeasonalTest):
    def test_confirmed_source_keeps_original_curator_citation(self):
        candidates=self.ask("wish ribbon")
        source=candidates["hits"][0]["source"]
        origin=self.call("story-provenance",{"source":source["ref"],"season":"autumn"},"operator")
        self.assertEqual(source["archive_desk"],origin["source"]["archive_desk"])
        self.assertEqual(origin["confirmed_uses"],1)
        self.assertEqual(origin["stories"][0]["ticket"],source["curator_ticket"])
        self.assertIn("竹笺",candidates["hits"][0]["excerpt"])

    def test_citation_only_route_excludes_hidden_source_prose(self):
        record=self.ask("water steps")["hits"][0]
        private=self.ask("Private reading turns in the former stream hut")
        self.assertEqual(record["source"]["permission"],"citation_only")
        self.assertIsNone(record["excerpt"])
        self.assertNotIn("Private reading",str(record))
        # A thematic fallback may still pick the story without exposing the source prose.
        self.assertTrue(all(r["excerpt"] is None or "Private reading" not in r["excerpt"] for r in private["hits"]))

    def test_punctuation_only_or_unicode_duplicate_aliases_are_rejected(self):
        body={"story":"ST-TERMS","pavilion":"PAV-W1","title":"Portrait workshop","synopsis":"Copy supplied by creator",
              "season":"autumn","topic":"photo","source":"ORAL-RIB","alternate_terms":["Photo","ＰＨＯＴＯ"]}
        self.reject("draft-story",body,role="operator")
        self.reject("draft-story",{**body,"alternate_terms":["!!!"]},role="operator")
        description=self.call("editorial-stories",{"season":"autumn"},"operator")
        self.assertNotIn("ST-TERMS",{item["story"] for item in description["stories"]})

    def test_declined_story_stays_out_of_draft_selection(self):
        self.story(review=False)
        decision=self.review("ST-EXTRA","declined")
        self.assertEqual(decision["state"],"declined")
        self.draft()
        detail=self.reject("select-story",{"edition":"AUT-02","story":"ST-EXTRA","operation":"include"},role="operator")
        self.assertIn("curator-confirmed",detail)
        self.assertEqual(self.call("story-provenance",{"source":"ORAL-RIB"})["confirmed_uses"],1)

    def test_independent_review_is_one_per_story(self):
        added=self.story(review=False)
        self.reject("approve-story",{"story":added["story"],"decision":"confirmed","ticket":"SELF-SIGN",
                                     "review_note":"Drafting desk attempted approval"},role="operator",status=403)
        sealed=self.review(added["story"])
        self.assertEqual(sealed["state"],"confirmed")
        self.reject("approve-story",{"story":added["story"],"decision":"declined","ticket":"SECOND-SIGN",
                                     "review_note":"Already decided claimant"})
        self.assertIn(sealed["story"],{r["story"] for r in self.call("editorial-stories",{"season":"autumn"})["stories"]})

    def test_excerpts_and_bibliographic_sources_have_distinct_authority(self):
        records=self.call("source-register",{"permission":"citation_only"})["sources"]
        self.assertEqual([item["ref"] for item in records],["BOOK-REF"])
        self.story(source="BOOK-REF")
        updated=self.call("story-provenance",{"source":"BOOK-REF"})
        self.assertEqual(updated["confirmed_uses"],2)
        self.assertEqual(updated["source"]["permission"],"citation_only")

    def test_unconfirmed_story_metadata_is_visible_only_to_editorial_role(self):
        self.story(review=False)
        draft=self.call("editorial-stories",{"season":"autumn"},"operator")
        self.assertEqual(draft["unchecked"],1)
        self.assertIn("ST-EXTRA",{r["story"] for r in draft["stories"]})
        self.reject("editorial-stories",{"season":"autumn"},role="viewer",status=403)
        result=self.ask("clay art")
        self.assertEqual(result["hits"],[])
        self.assertFalse(any(row["topic"]=="garden" for row in self.call("browse-themes",{"season":"autumn"})["themes"]))
        self.review("ST-EXTRA")
        self.assertEqual(self.call("editorial-stories",{"season":"autumn"})["unchecked"],0)
