from sqlalchemy.orm import Session
from ..db import crud, models
from typing import List, Dict, Any

def calculate_reorder_point(avg_daily_usage: float, lead_time_days: int, safety_stock: int) -> float:
    """
    Reorder Point = (Average Daily Usage × Lead Time) + Safety Stock
    """
    return (avg_daily_usage * lead_time_days) + safety_stock

def get_predictive_shortages(db: Session) -> List[Dict[str, Any]]:
    """
    Analyzes all inventory items against their parts to determine which are
    at risk of shortage before the shortage actually happens.
    """
    shortages = []
    
    parts = crud.get_parts(db, limit=1000)
    for part in parts:
        inventory_item = crud.get_inventory_item(db, part.id)
        if not inventory_item:
            continue
            
        current_stock = inventory_item.current_stock
        
        # Calculate reorder point
        reorder_point = calculate_reorder_point(
            avg_daily_usage=part.avg_daily_usage,
            lead_time_days=part.avg_lead_time_days,
            safety_stock=part.safety_stock
        )
        
        # If current stock is below reorder point, it's a predictive shortage
        if current_stock < reorder_point:
            shortages.append({
                "part_id": part.id,
                "part_number": part.part_number,
                "current_stock": current_stock,
                "reorder_point": reorder_point,
                "shortage_amount": reorder_point - current_stock,
                "urgency": "High" if current_stock == 0 else "Medium",
                "is_critical": part.is_critical
            })
            
    # Sort by criticality and then shortage amount
    shortages.sort(key=lambda x: (not x["is_critical"], -x["shortage_amount"]))
    return shortages

def check_stock_for_bom(db: Session, bom_id: int, required_quantity: int = 1) -> Dict[str, Any]:
    """
    Given a BOM and a desired production quantity, checks if we have enough stock.
    Returns any immediately missing items and predictively short items.
    """
    bom_items = db.query(models.BOMItem).filter(models.BOMItem.bom_id == bom_id).all()
    
    missing_now = []
    at_reorder_point = []
    
    for item in bom_items:
        total_needed = item.quantity * required_quantity
        inventory = crud.get_inventory_item(db, item.part_id)
        
        current_stock = inventory.current_stock if inventory else 0
        part = crud.get_part(db, item.part_id)
        
        if current_stock < total_needed:
            missing_now.append({
                "part_id": part.id,
                "part_number": part.part_number,
                "needed": total_needed,
                "have": current_stock
            })
            continue
            
        # Check taking this stock would dip us below reorder point
        reorder_point = calculate_reorder_point(
            part.avg_daily_usage, part.avg_lead_time_days, part.safety_stock
        )
        remaining_stock_after_run = current_stock - total_needed
        
        if remaining_stock_after_run < reorder_point:
             at_reorder_point.append({
                "part_id": part.id,
                "part_number": part.part_number,
                "remaining_after_run": remaining_stock_after_run,
                "reorder_point": reorder_point
            })
             
    return {
        "is_feasible": len(missing_now) == 0,
        "missing_now": missing_now,
        "at_reorder_point": at_reorder_point
    }
