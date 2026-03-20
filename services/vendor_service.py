from sqlalchemy.orm import Session
from ..db import crud, models
from typing import List, Dict

def calculate_vendor_score(
    on_time_delivery_pct: float,
    price_stability: float,
    quality_rejection_pct: float,
    communication_delay_hours: float,
    past_failure_penalty: float = 0.0
) -> float:
    """
    Computes a composite reliability score (0-100).
    Weights:
    - On time delivery: 40% (direct percentage)
    - Quality rejection: 30% (inverse)
    - Price stability: 20% (direct percentage)
    - Communication: 10% (inverse, assuming >48 is bad)
    """
    # Inverse scaling for negatives
    quality_score = max(0, 100 - (quality_rejection_pct * 10)) # 10% rejection = 0 score
    
    comm_score = 100
    if communication_delay_hours > 48:
        comm_score = 0
    elif communication_delay_hours > 24:
        comm_score = 50
        
    base_score = (
        (on_time_delivery_pct * 0.40) +
        (quality_score * 0.30) +
        (price_stability * 0.20) +
        (comm_score * 0.10)
    )
    
    final_score = base_score - past_failure_penalty
    return max(0, min(100, final_score))


def recalculate_all_vendor_scores(db: Session) -> None:
    """
    Updates scores for all vendors based on their base stats and historical failures.
    """
    vendors = crud.get_vendors(db, limit=1000)
    
    for vendor in vendors:
        # Calculate penalty from past failures (Learning Memory)
        failures = db.query(models.FailureHistory).filter(models.FailureHistory.vendor_id == vendor.id).all()
        penalty = 0.0
        for failure in failures:
            # 2 points penalty for every day of delay in history
            penalty += (failure.delay_days * 2)
            
        new_score = calculate_vendor_score(
            on_time_delivery_pct=vendor.on_time_delivery_pct,
            price_stability=vendor.price_stability,
            quality_rejection_pct=vendor.quality_rejection_pct,
            communication_delay_hours=vendor.communication_delay_hours,
            past_failure_penalty=penalty
        )
        crud.update_vendor_score(db, vendor.id, new_score)


def rank_vendors_for_part(db: Session, part_id: int) -> List[Dict]:
    """
    Returns a ranked list of vendors for a specific part based on their score, lead time, and price.
    """
    part_vendors = db.query(models.PartVendor).filter(models.PartVendor.part_id == part_id).all()
    
    results = []
    for pv in part_vendors:
        vendor = pv.vendor
        
        # We can create a composite "Choice Score" for this specific part
        # High reliability, low lead time, low price is best.
        # This is strictly a heuristic for ranking.
        
        results.append({
            "vendor_id": vendor.id,
            "vendor_name": vendor.name,
            "reliability_score": vendor.reliability_score,
            "lead_time_days": pv.lead_time_days,
            "price": pv.price,
            "moq": pv.moq
        })
        
    # Sort primarily by reliability, then shortest lead time
    results.sort(key=lambda x: (-x["reliability_score"], x["lead_time_days"]))
    return results
