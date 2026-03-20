# SCIE (Supply Chain Intelligence Engine)

An AI-driven Autonomous Procurement & Production Control System. This project evolves a basic procurement setup into a highly intelligent, predictive, and autonomous supply chain engine powered by LangGraph and LLMs (like OpenAI GPT-4o-mini).

## Overview
SCIE acts as an AI procurement engineer and supply-chain analyst. It takes a Bill of Materials (BOM) and automatically detects potential shortages, assesses supplier and component risks, optimises order costs (like MOQ and bulk discounts), and even generates Request for Quotations (RFQs) to the best-ranked vendors. When a part is completely unavailable, it leverages LLMs to suggest viable design changes or substitute components. 

The entire decision-making process is transparent, outputting a human-readable rationale for every action taken, while keeping a persistent memory of past supplier failures to continuously improve vendor reliability scoring.

## Key Features
- **Predictive Shortage Detection:** Analyzes current inventory against reorder points to flag items at risk before production stops.
- **Dynamic Risk Heatmap:** Flags Critical and Medium risk components based on stock levels, lead times, and vendor dependencies (e.g., single-source or imported parts).
- **Intelligent Vendor Ranking:** Scores and ranks vendors using historical data, including on-time delivery, price stability, quality rejection rates, and past failure penalties (Learning Memory).
- **Cost Optimisation:** Evaluates bulk discounts and Minimum Order Quantities (MOQ) to suggest cost-effective purchasing strategies.
- **Scenario Simulation:** Runs "what-if" disruption scenarios (e.g., a 14-day vendor delay) on high-risk parts to calculate the impact on production schedules.
- **AI Design Change Suggestions:** Uses an LLM (LangChain + OpenAI) to suggest substitute parts or redesigns when an item cannot be sourced from any vendor.
- **Customer Risk Assessment:** Maps component shortages to open POs/commitments to determine the overall risk to the customer (Red/Orange/Yellow/Green tiering).
- **Autonomous RFQ Generation:** Automatically drafts targeted Request for Quotation emails to the top-ranked vendors for short parts.
- **Executive Decision Rationale:** The Decision Engine clearly explains why it chose a vendor, bumped a quantity, or flagged a risk, providing an auditable plain-text summary.

## Project Structure
```text
ERP_AI/
├── .venv/                         # Virtual environment
├── test_sim.py                    # End-to-end simulation script to run the agent
├── seed_db.py                     # Script to populate the database with mock data
└── app/                           # Main Application Directory
    ├── main.py                    # FastAPI entry point
    ├── pyproject.toml             # Project dependencies (managed via uv)
    ├── routers/                   # FastAPI endpoints (API layer)
    ├── db/                        # Database layer
    │   ├── database.py            # SQLite connection setup and session maker
    │   ├── models.py              # SQLAlchemy DB models (Vendors, Parts, Inventory, AgentRunLogs, etc.)
    │   └── crud.py                # Database interaction and query functions
    ├── services/                  # Core Business Logic services
    │   ├── inventory_service.py   # Reorder point & stock checks
    │   ├── risk_engine.py         # Component & BOM risk scoring
    │   ├── vendor_service.py      # Vendor reliability scoring
    │   ├── forecasting_engine.py  # Simulation & PO cost optimization
    │   └── customer_risk_service.py # Customer commitment risk evaluation
    └── agents/                    # AI Agent workflow & LLM integration
        ├── langgraph_flow.py      # Main SCIE LangGraph agent state/nodes/edges
        └── llm_tools.py           # LLM wrapper for design change suggestions
```

## Setup & Running

1. **Pre-requisites:** 
   - Python 3.11+
   - `uv` installed
   - `OPENAI_API_KEY` set in your environment (for the AI Design Suggestions feature).

2. **Installation:**
   From the `app/` directory, create a virtual environment and install dependencies:
   ```bash
   uv venv
   uv pip install -r pyproject.toml
   ```

3. **Running the Simulation:**
   Activate your virtual environment, map the `PYTHONPATH` if necessary, and run the simulator from the `app/` directory:
   ```bash
   uv run python ../test_sim.py
   ```
   This will execute the full end-to-end LangGraph pipeline on `BOM ID = 1` and print the outcome, including shortages, LLM AI explanations, risk analysis, and RFQs generated.
