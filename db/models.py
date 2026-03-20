from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Text, JSON
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime
import json

Base = declarative_base()

class Vendor(Base):
    __tablename__ = "vendors"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    contact_email = Column(String)
    
    # Reliability metrics
    on_time_delivery_pct = Column(Float, default=100.0)
    price_stability = Column(Float, default=100.0)
    quality_rejection_pct = Column(Float, default=0.0)
    communication_delay_hours = Column(Float, default=24.0)
    
    # Calculated score
    reliability_score = Column(Float, default=100.0)

    parts = relationship("PartVendor", back_populates="vendor")
    rfqs = relationship("RFQ", back_populates="vendor")
    purchase_orders = relationship("PurchaseOrder", back_populates="vendor")
    failure_histories = relationship("FailureHistory", back_populates="vendor")


class Part(Base):
    __tablename__ = "parts"
    
    id = Column(Integer, primary_key=True, index=True)
    part_number = Column(String, unique=True, index=True)
    description = Column(String)
    category = Column(String) # e.g., 'Resistor', 'IC'
    
    # Critical flags
    is_critical = Column(Boolean, default=False)
    is_single_source = Column(Boolean, default=False)
    is_imported = Column(Boolean, default=False)
    
    # Lead time & stock parameters
    avg_lead_time_days = Column(Integer, default=14)
    safety_stock = Column(Integer, default=50)
    avg_daily_usage = Column(Float, default=5.0)
    
    inventory = relationship("InventoryItem", back_populates="part", uselist=False)
    vendors = relationship("PartVendor", back_populates="part")
    alternatives = relationship("AlternativePart", foreign_keys="AlternativePart.primary_part_id", back_populates="primary_part")


class AlternativePart(Base):
    __tablename__ = "alternative_parts"
    
    id = Column(Integer, primary_key=True, index=True)
    primary_part_id = Column(Integer, ForeignKey("parts.id"))
    substitute_part_id = Column(Integer, ForeignKey("parts.id"))
    compatibility_score = Column(Float, default=100.0) # E.g., same voltage/current tolerance
    
    primary_part = relationship("Part", foreign_keys=[primary_part_id], back_populates="alternatives")
    substitute_part = relationship("Part", foreign_keys=[substitute_part_id])


class PartVendor(Base):
    """Link between parts and vendors with specific lead times and pricing"""
    __tablename__ = "part_vendors"
    
    id = Column(Integer, primary_key=True, index=True)
    part_id = Column(Integer, ForeignKey("parts.id"))
    vendor_id = Column(Integer, ForeignKey("vendors.id"))
    
    lead_time_days = Column(Integer)
    price = Column(Float)
    moq = Column(Integer, default=1) # Minimum Order Quantity
    
    part = relationship("Part", back_populates="vendors")
    vendor = relationship("Vendor", back_populates="parts")


class InventoryItem(Base):
    __tablename__ = "inventory"
    
    id = Column(Integer, primary_key=True, index=True)
    part_id = Column(Integer, ForeignKey("parts.id"), unique=True)
    current_stock = Column(Integer, default=0)
    reserved_stock = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.utcnow)
    
    part = relationship("Part", back_populates="inventory")


class BOM(Base):
    __tablename__ = "boms"
    
    id = Column(Integer, primary_key=True, index=True)
    product_name = Column(String, index=True)
    version = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    items = relationship("BOMItem", back_populates="bom")


class BOMItem(Base):
    __tablename__ = "bom_items"
    
    id = Column(Integer, primary_key=True, index=True)
    bom_id = Column(Integer, ForeignKey("boms.id"))
    part_id = Column(Integer, ForeignKey("parts.id"))
    quantity = Column(Integer)
    
    bom = relationship("BOM", back_populates="items")
    part = relationship("Part")


class RFQ(Base):
    __tablename__ = "rfqs"
    
    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"))
    status = Column(String, default="Draft") # Draft, Sent, Replied, Rejected
    created_at = Column(DateTime, default=datetime.utcnow)
    ai_generated_email = Column(Text)
    
    vendor = relationship("Vendor", back_populates="rfqs")
    items = relationship("RFQItem", back_populates="rfq")


class RFQItem(Base):
    __tablename__ = "rfq_items"
    
    id = Column(Integer, primary_key=True, index=True)
    rfq_id = Column(Integer, ForeignKey("rfqs.id"))
    part_id = Column(Integer, ForeignKey("parts.id"))
    quantity = Column(Integer)
    
    rfq = relationship("RFQ", back_populates="items")
    part = relationship("Part")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    
    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"))
    status = Column(String, default="Pending") # Pending, Approved, Sent, fulfilled
    total_cost = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    vendor = relationship("Vendor", back_populates="purchase_orders")


class FailureHistory(Base):
    __tablename__ = "failure_history"
    
    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"))
    part_id = Column(Integer, ForeignKey("parts.id"))
    delay_days = Column(Integer)
    reason = Column(String)
    occurred_at = Column(DateTime, default=datetime.utcnow)
    
    vendor = relationship("Vendor", back_populates="failure_histories")
    part = relationship("Part")


class AgentRunLog(Base):
    """
    Persists every SCIE agent run for learning memory and audit trail.
    """
    __tablename__ = "agent_run_logs"

    id = Column(Integer, primary_key=True, index=True)
    bom_id = Column(Integer, nullable=True)
    run_at = Column(DateTime, default=datetime.utcnow)

    # Outcome metrics
    shortages_found = Column(Integer, default=0)
    high_risk_count = Column(Integer, default=0)
    rfqs_created = Column(Integer, default=0)
    no_vendor_parts_count = Column(Integer, default=0)

    # Full summaries stored as JSON/Text
    risk_summary = Column(JSON, nullable=True)          # high_risk_parts list
    optimization_suggestions = Column(JSON, nullable=True)
    design_suggestions = Column(JSON, nullable=True)
    customer_risk_summary = Column(Text, nullable=True)
    ai_explanation = Column(Text, nullable=True)
    actions_taken = Column(JSON, nullable=True)
