from app.db.database import init_db, SessionLocal
from app.db import models

def seed():
    init_db()
    db = SessionLocal()
    
    # 1. Vendors
    v1 = models.Vendor(name="Global Electronics", contact_email="sales@gel.com", on_time_delivery_pct=95.0, price_stability=90.0, quality_rejection_pct=2.0)
    v2 = models.Vendor(name="Shenzhen Circuits", contact_email="orders@szc.cn", on_time_delivery_pct=80.0, price_stability=85.0, quality_rejection_pct=5.0)
    db.add_all([v1, v2])
    db.commit()
    
    # 2. Parts
    p1 = models.Part(part_number="RES-10K", description="10K Ohm Resistor", category="Passive", avg_lead_time_days=10, safety_stock=500, avg_daily_usage=50)
    p2 = models.Part(part_number="MCU-ESP32", description="ESP32 Microcontroller", category="IC", is_critical=True, is_single_source=True, avg_lead_time_days=30, safety_stock=100, avg_daily_usage=10)
    db.add_all([p1, p2])
    db.commit()
    
    # 3. PartVendors
    pv1 = models.PartVendor(part_id=p1.id, vendor_id=v1.id, lead_time_days=10, price=0.01, moq=1000)
    pv2 = models.PartVendor(part_id=p2.id, vendor_id=v2.id, lead_time_days=30, price=2.50, moq=100)
    db.add_all([pv1, pv2])
    db.commit()
    
    # 4. Inventory (Create a predictive shortage for p2!)
    i1 = models.InventoryItem(part_id=p1.id, current_stock=2000) # Reorder = 50*10+500=1000. 2000 is fine.
    # Reorder point = 10 * 30 + 100 = 400. Stock=350 is a shortage.
    i2 = models.InventoryItem(part_id=p2.id, current_stock=350) 
    db.add_all([i1, i2])
    db.commit()
    
    print("Database seeded with test data!")
    
if __name__ == "__main__":
    seed()
