"""
test_sim.py
-----------
End-to-end test for the SCIE procurement agent.
Run from the project root:
    uv run python test_sim.py
"""
import sys
import os

# Ensure the package root is importable
import sys
import os

# Ensure the package root is importable
sys.path.insert(0, os.path.dirname(__file__))

# Auto-create any missing DB tables (e.g., agent_run_logs)
from app.db.database import init_db
init_db()

from app.agents.langgraph_flow import run_procurement_agent


print("=" * 60)
print("SCIE — Full Agent Run (BOM ID = 1)")
print("=" * 60)

result = run_procurement_agent(bom_id=1)

# Print each state section
section_order = [
    "shortages",
    "high_risk_parts",
    "no_vendor_parts",
    "vendor_options",
    "scenario_results",
    "design_suggestions",
    "customer_risk",
    "optimization_suggestions",
    "actions_taken",
    "ai_explanation",
]

for key in section_order:
    value = result.get(key)
    print(f"\n{'-'*55}")
    print(f"  {key.upper()}")
    print(f"{'-'*55}")
    if isinstance(value, list):
        if value:
            for item in value:
                print(f"  • {item}")
        else:
            print("  (none)")
    elif isinstance(value, dict):
        if value:
            for k, v in value.items():
                print(f"  {k}: {v}")
        else:
            print("  (empty)")
    else:
        print(f"  {value}")

print(f"\n{'=' * 60}")
print("Agent run complete.")
print("=" * 60)
