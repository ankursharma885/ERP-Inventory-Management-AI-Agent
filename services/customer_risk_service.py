from sqlalchemy.orm import Session
from ..db import crud, models
from typing import List, Dict, Any


def assess_customer_commitment_risk(
    db: Session, shortages: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Assesses the risk to open customer commitments (Purchase Orders / deliveries)
    given the current list of part shortages.

    Logic:
      - Looks at open/Pending POs in the DB that consume critical/short parts.
      - Each short part that is_critical raises commitment risk.
      - Returns an overall risk tier and a per-part breakdown.
    """
    if not shortages:
        return {
            "overall_risk": "Low",
            "risk_tier": "Green",
            "affected_orders": 0,
            "breakdown": [],
            "summary": "No shortages detected — customer commitments are safe.",
        }

    short_part_ids = {s["part_id"] for s in shortages}
    critical_short_ids = {s["part_id"] for s in shortages if s.get("is_critical")}
    high_urgency_ids = {s["part_id"] for s in shortages if s.get("urgency") == "High"}

    breakdown: List[Dict[str, Any]] = []
    affected_orders = 0

    # Check open POs — these represent vendor-side orders; we use them as a
    # proxy for production commitments since there is no customer-order table yet.
    open_pos = (
        db.query(models.PurchaseOrder)
        .filter(models.PurchaseOrder.status.in_(["Pending", "Approved"]))
        .all()
    )
    affected_orders = len(open_pos)

    for shortage in shortages:
        part = crud.get_part(db, shortage["part_id"])
        if not part:
            continue

        risk_level = "Low"
        if shortage["part_id"] in critical_short_ids and shortage["part_id"] in high_urgency_ids:
            risk_level = "Critical"
        elif shortage["part_id"] in critical_short_ids:
            risk_level = "High"
        elif shortage["part_id"] in high_urgency_ids:
            risk_level = "Medium"

        breakdown.append(
            {
                "part_id": part.id,
                "part_number": part.part_number,
                "is_critical": part.is_critical,
                "shortage_amount": shortage["shortage_amount"],
                "urgency": shortage["urgency"],
                "commitment_risk": risk_level,
            }
        )

    # Roll up to overall risk
    risk_scores = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
    if breakdown:
        max_risk = max(breakdown, key=lambda x: risk_scores.get(x["commitment_risk"], 0))
        overall = max_risk["commitment_risk"]
    else:
        overall = "Low"

    tier_map = {"Critical": "Red", "High": "Orange", "Medium": "Yellow", "Low": "Green"}

    return {
        "overall_risk": overall,
        "risk_tier": tier_map.get(overall, "Green"),
        "affected_orders": affected_orders,
        "breakdown": breakdown,
        "summary": (
            f"{len(breakdown)} short parts pose a '{overall}' risk to "
            f"{affected_orders} open production/vendor orders."
        ),
    }
