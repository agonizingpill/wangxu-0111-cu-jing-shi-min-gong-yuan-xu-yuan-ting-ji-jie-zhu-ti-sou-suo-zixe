"""Curator fixture built through the normal command storage and seeding contract."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import seed
from domain.seed import BASE, SEASON, SHEET
from runtime.dispatch import invoke
from runtime.errors import BusinessError


class SeasonalTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="seasonal-stories-")
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "themes.sqlite3"
        seed(self.path)

    def call(self, command, body=None, role="admin"):
        return invoke(command, {} if body is None else body, role, self.path)

    def reject(self, command, body, *, role="admin", status=409, code=None):
        with self.assertRaises(BusinessError) as failure:
            self.call(command, body, role)
        self.assertEqual(failure.exception.status, status)
        if code:
            self.assertEqual(failure.exception.code, code)
        return str(failure.exception)

    def survey(self, site, status, *, ticket="SURVEY-2", role="admin"):
        approach = self.call("pavilion-approach", {"pavilion":site}, "viewer")
        return self.call("survey-access", {
            "pavilion":site, "status":status, "receipt":ticket, "previous_revision":approach["revision"],
            "field_note":"Duty staff checked clear path and railway",
        }, role)

    def story(self, code="ST-EXTRA", *, season=SEASON, topic="wish", source="ORAL-RIB", review=True, **extra):
        draft = {
            "story":code, "pavilion":"PAV-W1", "title":"Visitors beside the clay art",
            "synopsis":"A guide prepared a new artwork recollection", "season":season,
            "topic":topic, "source":source, "alternate_terms":["clay art","fall leaves"], **extra,
        }
        added = self.call("draft-story",draft,"operator")
        if review:
            return self.review(code)
        return added

    def review(self, code, action="confirmed"):
        return self.call("approve-story",{
            "story":code,"decision":action,"ticket":f"APP-{code}","review_note":"Curator proof matched source",
        })

    def draft(self, code="AUT-02", *, season=SEASON, before=BASE):
        return self.call("open-season",{"edition":code,"season":season,"predecessor":before})

    def selection(self, story, *, code="AUT-02", fallback=False, action="include"):
        return self.call("select-story",{"edition":code,"story":story,"operation":action,"fallback":fallback},"operator")

    def fit(self, edition="AUT-02", ref="COMPARE-2", checklist=SHEET):
        return self.call("compare-lookup", {"edition":edition,"checklist":checklist,"ref":ref},"operator")

    def release(self, edition="AUT-02", proof="COMPARE-2"):
        return self.call("release-season", {"edition":edition,"comparison":proof,"label_receipt":f"SIGN-{edition}"})

    def ask(self, query, *, season=SEASON, limit=6):
        return self.call("season-search", {"query":query,"season":season,"limit":limit}, "viewer")
