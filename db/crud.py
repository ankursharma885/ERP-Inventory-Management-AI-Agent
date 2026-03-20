from sqlalchemy.orm import Session
from . import models

# -- Vendors --
def get_vendor(db: Session, vendor_id: int):
    return db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()

def get_vendors(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Vendor).offset(skip).limit(limit).all()

def create_vendor(db: Session, vendor_data: dict):
    db_vendor = models.Vendor(**vendor_data)
    db.add(db_vendor)
    db.commit()
    db.refresh(db_vendor)
    return db_vendor

def update_vendor_score(db: Session, vendor_id: int, new_score: float):
    vendor = get_vendor(db, vendor_id)
    if vendor:
        vendor.reliability_score = new_score
        db.commit()
        db.refresh(vendor)
    return vendor

# -- Parts --
def get_part(db: Session, part_id: int):
    return db.query(models.Part).filter(models.Part.id == part_id).first()

def get_part_by_number(db: Session, part_num: str):
    return db.query(models.Part).filter(models.Part.part_number == part_num).first()

def get_parts(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Part).offset(skip).limit(limit).all()

def create_part(db: Session, part_data: dict):
    db_part = models.Part(**part_data)
    db.add(db_part)
    db.commit()
    db.refresh(db_part)
    return db_part

# -- Inventory --
def get_inventory_item(db: Session, part_id: int):
    return db.query(models.InventoryItem).filter(models.InventoryItem.part_id == part_id).first()

def update_inventory_stock(db: Session, part_id: int, new_stock: int):
    item = get_inventory_item(db, part_id)
    if item:
        item.current_stock = new_stock
        db.commit()
        db.refresh(item)
    return item

def create_inventory_item(db: Session, inventory_data: dict):
    db_item = models.InventoryItem(**inventory_data)
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

# -- BOM --
def create_bom(db: Session, bom_data: dict, items: list[dict]):
    db_bom = models.BOM(**bom_data)
    db.add(db_bom)
    db.commit()
    db.refresh(db_bom)
    
    for item_data in items:
        db_item = models.BOMItem(bom_id=db_bom.id, **item_data)
        db.add(db_item)
        
    db.commit()
    return db_bom

# -- RFQ --
def create_rfq(db: Session, vendor_id: int, ai_email: str):
    db_rfq = models.RFQ(vendor_id=vendor_id, ai_generated_email=ai_email)
    db.add(db_rfq)
    db.commit()
    db.refresh(db_rfq)
    return db_rfq

# -- Failure History --
def log_failure(db: Session, vendor_id: int, part_id: int, delay_days: int, reason: str):
    failure = models.FailureHistory(
        vendor_id=vendor_id, 
        part_id=part_id, 
        delay_days=delay_days, 
        reason=reason
    )
    db.add(failure)
    db.commit()
    db.refresh(failure)
    return failure


# -- Agent Run Log (Learning Memory) --
def log_agent_run(
    db: Session,
    bom_id: int,
    shortages_found: int,
    high_risk_count: int,
    rfqs_created: int,
    no_vendor_parts_count: int,
    risk_summary: list,
    optimization_suggestions: list,
    design_suggestions: list,
    customer_risk_summary: str,
    ai_explanation: str,
    actions_taken: list,
):
    """
    Persists a summary of an agent run for learning memory and audit trail.
    """
    run_log = models.AgentRunLog(
        bom_id=bom_id,
        shortages_found=shortages_found,
        high_risk_count=high_risk_count,
        rfqs_created=rfqs_created,
        no_vendor_parts_count=no_vendor_parts_count,
        risk_summary=risk_summary,
        optimization_suggestions=optimization_suggestions,
        design_suggestions=design_suggestions,
        customer_risk_summary=customer_risk_summary,
        ai_explanation=ai_explanation,
        actions_taken=actions_taken,
    )
    db.add(run_log)
    db.commit()
    db.refresh(run_log)
    return run_log
