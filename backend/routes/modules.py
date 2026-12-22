from fastapi import APIRouter

from backend.modules.m1_low_visibility import assess_low_visibility
from backend.modules.m2_night_vehicle import module_status as m2_status
from backend.modules.m4_driver_drowsiness import module_status as m4_status
from backend.modules.m5_privacy import store_anonymous_event
from backend.modules.m6_people_animals import module_status as m6_status


router = APIRouter(prefix="/api/modules", tags=["modules"])


@router.get("")
async def module_statuses():
    return {
        "M1": {
            "status": "RULE-BASED READY",
            "low_visibility": assess_low_visibility(None, False),
        },
        "M2": m2_status(),
        "M3": {"status": "RULE-BASED READY", "category": "UNKNOWN"},
        "M4": m4_status(),
        "M5": {
            "status": "ACTIVE",
            "raw_images_saved": False,
            "facial_identity_tracking": False,
            "retention_policy": "anonymous_metadata_only",
        },
        "M6": m6_status(),
    }
