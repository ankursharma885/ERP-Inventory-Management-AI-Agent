from sqlalchemy.orm import Session
from ..db import crud, models
from typing import List, Dict, Any

def calculate_part_risk(db: Session, part_id: int) -> Dict[str, Any]:
    """
    Risk Score = Lead Time Weight + Vendor Risk + Stock Risk
    """
    part = crud.get_part(db, part_id)
    if not part:
        return {}
        
    inventory = crud.get_inventory_item(db, part_id)
    current_stock = inventory.current_stock if inventory else 0
    
    # Stock Risk (0-40)
    stock_risk = 0
    if current_stock == 0:
        stock_risk = 40
    elif current_stock < part.safety_stock:
        stock_risk = 20
        
    # Lead Time Weight (0-30)
    lead_time_risk = min(30, (part.avg_lead_time_days / 30) * 10) # 90 days = 30 risk
    
    # Vendor Risk (0-30)
    vendor_risk = 0
    if part.is_single_source:
        vendor_risk = 30
    elif part.is_imported:
        vendor_risk = 20
    else:
        vendor_risk = 10
        
    total_risk = stock_risk + lead_time_risk + vendor_risk
    
    # Classification
    risk_level = "Low"
    if total_risk > 70:
        risk_level = "Critical"
    elif total_risk > 40:
        risk_level = "Medium"
        
    return {
        "part_id": part.id,
        "part_number": part.part_number,
        "risk_score": total_risk,
        "risk_level": risk_level,
        "factors": {
            "stock_risk": stock_risk,
            "lead_time_risk": lead_time_risk,
            "vendor_risk": vendor_risk
        }
    }


def generate_bom_risk_heatmap(db: Session, bom_id: int) -> Dict[str, Any]:
    """
    Evaluates all parts in a BOM and classifies them by risk, returning a heatmap overview.
    """
    bom = db.query(models.BOM).filter(models.BOM.id == bom_id).first()
    if not bom:
        return {}
        
    heatmap = {
        "Critical": [],
        "Medium": [],
        "Low": []
    }
    
    total_score = 0
    
    for item in bom.items:
        risk_data = calculate_part_risk(db, item.part_id)
        if not risk_data:
            continue
            
        heatmap[risk_data["risk_level"]].append(risk_data)
        total_score += risk_data["risk_score"]
        
    avg_score = total_score / len(bom.items) if bom.items else 0
    
    return {
        "bom_id": bom.id,
        "average_risk_score": avg_score,
        "heatmap": heatmap
    }
