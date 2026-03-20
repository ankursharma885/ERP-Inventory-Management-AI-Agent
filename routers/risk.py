from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..db.database import get_db
from ..services import risk_engine, forecasting_engine

router = APIRouter(
    prefix="/risk",
    tags=["risk"]
)

@router.get("/heatmap/bom/{bom_id}")
def get_bom_risk_heatmap(bom_id: int, db: Session = Depends(get_db)):
    """
    Returns a JSON structure representing Critical/Medium/Low grouped parts for UI mapping.
    """
    heatmap = risk_engine.generate_bom_risk_heatmap(db, bom_id)
    if not heatmap:
        raise HTTPException(status_code=404, detail="BOM not found or empty")
    return heatmap

@router.get("/simulate/delay")
def simulate_vendor_delay_scenario(bom_id: int, part_id: int, delay_days: int, db: Session = Depends(get_db)):
    """
    Runs a "What-If" scenario for management dashboard.
    """
    simulation = forecasting_engine.simulate_vendor_delay(db, bom_id, part_id, delay_days)
    return simulation
