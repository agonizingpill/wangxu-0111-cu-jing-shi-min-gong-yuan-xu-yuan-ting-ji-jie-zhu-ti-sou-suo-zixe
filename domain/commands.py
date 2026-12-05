"""Publish seasonal story and visitor comparison operations."""
from domain import offline_contrast, pavilion_access, seasonal_editions, story_collection, story_recall

ALL={"admin","operator","viewer"}
STAFF={"admin","operator"}
ADMIN={"admin"}
OP={"operator"}

OPERATIONS={
    "add-pavilion":(pavilion_access.register,ADMIN),
    "survey-access":(pavilion_access.permission,STAFF),
    "park-locations":(pavilion_access.access_view,ALL),
    "pavilion-approach":(pavilion_access.approach,ALL),
    "pavilion-history":(pavilion_access.records,STAFF),
    "archive-source":(story_collection.register_source,ADMIN),
    "draft-story":(story_collection.register,OP),
    "approve-story":(story_collection.review,ADMIN),
    "editorial-stories":(story_collection.editorial_desk,STAFF),
    "source-register":(story_collection.source_register,STAFF),
    "story-provenance":(story_collection.provenance,STAFF),
    "open-season":(seasonal_editions.add,ADMIN),
    "select-story":(seasonal_editions.select,STAFF),
    "inspect-season":(seasonal_editions.examine,STAFF),
    "list-season-editions":(seasonal_editions.registry,STAFF),
    "release-season":(seasonal_editions.publish,ADMIN),
    "season-search":(story_recall.public_search,ALL),
    "browse-themes":(story_recall.browse_themes,ALL),
    "preview-story-search":(story_recall.preview,STAFF),
    "open-checklist":(offline_contrast.open_sheet,STAFF),
    "add-visitor-example":(offline_contrast.ask,OP),
    "seal-checklist":(offline_contrast.seal,ADMIN),
    "compare-lookup":(offline_contrast.assess,STAFF),
    "read-comparison":(offline_contrast.result,STAFF),
    "compare-reports":(offline_contrast.compare_reports,STAFF),
    "comparison-followups":(offline_contrast.followups,STAFF),
}

NO_REPLAY={"park-locations","pavilion-approach","pavilion-history","editorial-stories","inspect-season",
           "season-search","preview-story-search","read-comparison","source-register","story-provenance",
           "list-season-editions","browse-themes","compare-reports","comparison-followups"}
