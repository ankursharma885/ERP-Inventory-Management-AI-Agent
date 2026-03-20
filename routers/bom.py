from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..db.database import get_db
from ..db import crud
from typing import Dict, Any

router = APIRouter(
    prefix="/bom",
    tags=["bom"]
)

@router.post("/upload")
def upload_bom(bom_data: Dict[str, Any], db: Session = Depends(get_db)):
    """
    Mock endpoint to parse and save BOM.
    """
    # Ex: bom_data = {"product_name": "Espresso Machine", "version": "1.0", "items": [{"part_id": 1, "quantity": 10}]}
    bom = crud.create_bom(db, bom_data={"product_name": bom_data["product_name"], "version": bom_data["version"]}, items=bom_data["items"])
    return {"message": "BOM Uploaded and stored", "bom_id": bom.id}

@router.get("/{bom_id}")
def get_bom(bom_id: int, db: Session = Depends(get_db)):
    bom = db.query(crud.models.BOM).filter(crud.models.BOM.id == bom_id).first()
    if not bom:
        raise HTTPException(status_code=404, detail="BOM not found")
    return bom
