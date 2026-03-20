from sqlalchemy.orm import Session
from ..db import crud, models
from typing import List, Dict, Any

def simulate_vendor_delay(db: Session, bom_id: int, delayed_part_id: int, delay_days: int) -> Dict[str, Any]:
    """
    Simulates: "What happens if supplier delays 10 days for part X?"
    Returns the production shift impact and probability.
    """
    part = crud.get_part(db, delayed_part_id)
    if not part:
        return {"error": "Part not found"}
        
    inventory = crud.get_inventory_item(db, delayed_part_id)
    
    current_stock = inventory.current_stock if inventory else 0
    
    # Calculate how many days of stock we have left based on daily usage
    days_of_stock = 0
    if part.avg_daily_usage > 0:
        days_of_stock = current_stock / part.avg_daily_usage
        
    # If delay > days of stock remaining, production is shifted
    production_shifted_days = max(0, delay_days - days_of_stock)
    
    return {
        "simulated_delay_days": delay_days,
        "part_number": part.part_number,
        "current_stock_days": days_of_stock,
        "production_shifted_days": production_shifted_days,
        "impact_criticality": "High" if production_shifted_days > 0 else "Low"
    }

def optimize_po_cost(db: Session, required_parts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Agent calls this to suggest Alternate components, bulk discounts, MOQ optimzation.
    required_parts = [{"part_id": 1, "needed_qty": 50}]
    """
    optimization_suggestions = []
    total_estimated_cost = 0.0
    
    for req in required_parts:
        part_id = req["part_id"]
        qty = req["needed_qty"]
        
        # Check vendors for this part
        vendors = db.query(models.PartVendor).filter(models.PartVendor.part_id == part_id).all()
        if not vendors:
             continue
             
        # Find cheapest vendor that can fulfill MOQ
        best_vendor = min(vendors, key=lambda v: v.price)
        suggested_qty = max(qty, best_vendor.moq)
        
        cost = suggested_qty * best_vendor.price
        total_estimated_cost += cost
        
        # Check bulk or alt suggestions
        if suggested_qty > qty:
            optimization_suggestions.append(f"Bumped order qty from {qty} to {suggested_qty} to meet MOQ for Part ID {part_id}")
            
        # Check alternatives
        alts = db.query(models.AlternativePart).filter(models.AlternativePart.primary_part_id == part_id).all()
        for alt in alts:
            alt_vendors = db.query(models.PartVendor).filter(models.PartVendor.part_id == alt.substitute_part_id).all()
            if alt_vendors:
                cheapest_alt = min(alt_vendors, key=lambda v: v.price)
                if cheapest_alt.price < best_vendor.price:
                     optimization_suggestions.append(f"Consider Alternative {alt.substitute_part.part_number} instead of primary part for {cheapest_alt.price} cost vs {best_vendor.price}")
                     
    return {
        "estimated_cost": total_estimated_cost,
        "suggestions": optimization_suggestions
    }
