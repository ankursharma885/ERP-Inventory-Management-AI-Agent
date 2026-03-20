"""
langgraph_flow.py
-----------------
SCIE — Supply Chain Intelligence Engine
Full conditional LangGraph agent with:
  - Predictive shortage detection
  - Risk heatmap
  - Vendor reliability ranking
  - Cost optimisation
  - Scenario simulation (disruption what-if)
  - LLM-powered design change suggestions
  - Customer commitment risk assessment
  - Learning memory (RFQ log + vendor score recalculation + AgentRunLog)
  - AI explanation / executive rationale
"""

from typing import TypedDict, Annotated, List, Dict, Any, Literal
from langgraph.graph import StateGraph, END
from sqlalchemy.orm import Session

from ..db.database import SessionLocal
from ..db import crud, models
from ..services import (
    inventory_service,
    vendor_service,
    risk_engine,
    forecasting_engine,
    customer_risk_service,
)
from ..agents.llm_tools import suggest_design_changes


# ---------------------------------------------------------------------------
# 1. Agent State
# ---------------------------------------------------------------------------

class AgentState(TypedDict):
    bom_id: int
    bom_data: Dict[str, Any]

    # Core pipeline outputs
    shortages: List[Dict[str, Any]]
    high_risk_parts: List[Dict[str, Any]]
    no_vendor_parts: List[Dict[str, Any]]          # parts with 0 vendor options
    vendor_options: Dict[int, List[Dict[str, Any]]] # part_id -> ranked vendors

    # Enhancement outputs
    scenario_results: List[Dict[str, Any]]          # disruption simulation
    design_suggestions: List[str]                   # LLM redesign suggestions
    customer_risk: Dict[str, Any]                   # commitment risk summary

    # Decision / reporting
    optimization_suggestions: List[str]
    ai_explanation: str
    actions_taken: List[str]


# ---------------------------------------------------------------------------
# 2. DB helper
# ---------------------------------------------------------------------------

def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. Nodes
# ---------------------------------------------------------------------------

def bom_parser_node(state: AgentState) -> dict:
    """Ingests BOM — expects state.bom_id to be pre-populated."""
    print(f"[bom_parser] Parsing BOM ID: {state.get('bom_id')}")
    return {
        "shortages": [],
        "high_risk_parts": [],
        "no_vendor_parts": [],
        "vendor_options": {},
        "scenario_results": [],
        "design_suggestions": [],
        "customer_risk": {},
        "optimization_suggestions": [],
        "ai_explanation": "",
        "actions_taken": ["BOM parsed"],
    }


def inventory_check_node(state: AgentState) -> dict:
    """Checks for predictive and actual shortages across all inventory."""
    db = next(get_db())
    shortages = inventory_service.get_predictive_shortages(db)

    actions = state.get("actions_taken", [])
    actions.append(f"Inventory check: {len(shortages)} shortage(s) detected")
    print(f"[inventory_check] {len(shortages)} shortage(s)")
    return {"shortages": shortages, "actions_taken": actions}


def risk_analyzer_node(state: AgentState) -> dict:
    """Flags high/critical risk components from the shortage list."""
    db = next(get_db())
    high_risk = []

    for shortage in state.get("shortages", []):
        risk = risk_engine.calculate_part_risk(db, shortage["part_id"])
        if risk and risk.get("risk_level") in ("Critical", "Medium"):
            high_risk.append(risk)

    actions = state.get("actions_taken", [])
    actions.append(
        f"Risk analysis: {len(high_risk)} high/critical risk part(s) in shortage"
    )
    print(f"[risk_analyzer] {len(high_risk)} high-risk part(s)")
    return {"high_risk_parts": high_risk, "actions_taken": actions}


def vendor_lookup_node(state: AgentState) -> dict:
    """
    Ranks vendors for each short part.
    Also identifies parts with NO vendor options (triggers LLM design node).
    """
    db = next(get_db())
    vendor_opts: Dict[int, List[Dict]] = {}
    no_vendor_parts: List[Dict] = []

    for shortage in state.get("shortages", []):
        part_id = shortage["part_id"]
        vendors = vendor_service.rank_vendors_for_part(db, part_id)
        vendor_opts[part_id] = vendors
        if not vendors:
            part = crud.get_part(db, part_id)
            if part:
                no_vendor_parts.append({
                    "part_id": part.id,
                    "part_number": part.part_number,
                    "description": part.description or "",
                    "category": part.category or "Unknown",
                })

    actions = state.get("actions_taken", [])
    actions.append(
        f"Vendor lookup: ranked vendors for {len(vendor_opts)} part(s); "
        f"{len(no_vendor_parts)} part(s) have NO vendor"
    )
    print(f"[vendor_lookup] {len(no_vendor_parts)} part(s) with no vendor")
    return {
        "vendor_options": vendor_opts,
        "no_vendor_parts": no_vendor_parts,
        "actions_taken": actions,
    }


def cost_optimizer_node(state: AgentState) -> dict:
    """Finds MOQ optimisations, bulk discounts, and cheaper alternatives."""
    db = next(get_db())
    shortages = state.get("shortages", [])

    reqs = [
        {"part_id": s["part_id"], "needed_qty": s["shortage_amount"]}
        for s in shortages
    ]
    opt_result = forecasting_engine.optimize_po_cost(db, reqs)

    actions = state.get("actions_taken", [])
    actions.append(
        f"Cost optimiser: {len(opt_result['suggestions'])} suggestion(s) generated"
    )
    print(f"[cost_optimizer] {len(opt_result['suggestions'])} suggestion(s)")
    return {
        "optimization_suggestions": opt_result["suggestions"],
        "actions_taken": actions,
    }


def scenario_simulator_node(state: AgentState) -> dict:
    """
    Runs a 'what-if' disruption simulation for every high-risk part.
    Default scenario: supplier delays by 14 days.
    """
    db = next(get_db())
    bom_id = state.get("bom_id", 1)
    high_risk = state.get("high_risk_parts", [])
    results = []

    for risk_part in high_risk:
        sim = forecasting_engine.simulate_vendor_delay(
            db, bom_id, risk_part["part_id"], delay_days=14
        )
        results.append(sim)

    actions = state.get("actions_taken", [])
    actions.append(
        f"Scenario simulation: modelled 14-day delay for "
        f"{len(high_risk)} high-risk part(s)"
    )
    print(f"[scenario_simulator] Simulated {len(high_risk)} part(s)")
    return {"scenario_results": results, "actions_taken": actions}


def design_change_node(state: AgentState) -> dict:
    """
    Calls GPT-4o-mini to suggest redesigns / substitutes for parts with no vendors.
    """
    db = next(get_db())
    no_vendor_parts = state.get("no_vendor_parts", [])
    suggestions: List[str] = []

    for nvp in no_vendor_parts:
        # Pull DB alternatives list
        alts_db = db.query(models.AlternativePart).filter(
            models.AlternativePart.primary_part_id == nvp["part_id"]
        ).all()
        alt_numbers = [
            a.substitute_part.part_number for a in alts_db if a.substitute_part
        ]

        suggestion = suggest_design_changes(
            part_number=nvp["part_number"],
            description=nvp["description"],
            category=nvp["category"],
            alternatives=alt_numbers,
        )
        suggestions.append(f"[{nvp['part_number']}] {suggestion}")

    actions = state.get("actions_taken", [])
    actions.append(
        f"LLM design changes: {len(suggestions)} suggestion(s) for no-vendor part(s)"
    )
    print(f"[design_change] {len(suggestions)} LLM suggestion(s)")
    return {"design_suggestions": suggestions, "actions_taken": actions}


def customer_risk_node(state: AgentState) -> dict:
    """Assesses customer commitment risk given the current shortages."""
    db = next(get_db())
    shortages = state.get("shortages", [])

    risk_summary = customer_risk_service.assess_customer_commitment_risk(db, shortages)

    actions = state.get("actions_taken", [])
    actions.append(
        f"Customer risk: overall '{risk_summary['overall_risk']}' "
        f"({risk_summary['risk_tier']}) — {risk_summary['summary']}"
    )
    print(f"[customer_risk] Overall risk: {risk_summary['overall_risk']}")
    return {"customer_risk": risk_summary, "actions_taken": actions}


def learning_memory_node(state: AgentState) -> dict:
    """
    Persists run outcomes to DB (learning memory):
      1. Recalculates all vendor reliability scores.
      2. Logs this agent run to AgentRunLog.
    """
    db = next(get_db())

    # Recalculate vendor scores (incorporates FailureHistory)
    vendor_service.recalculate_all_vendor_scores(db)

    # Count RFQs that will be created (look-ahead from vendor_options)
    shortages = state.get("shortages", [])
    vendor_options = state.get("vendor_options", {})
    rfq_count = sum(
        1 for s in shortages if vendor_options.get(s["part_id"])
    )

    # Persist the run log
    customer_risk = state.get("customer_risk", {})
    crud.log_agent_run(
        db=db,
        bom_id=state.get("bom_id"),
        shortages_found=len(shortages),
        high_risk_count=len(state.get("high_risk_parts", [])),
        rfqs_created=rfq_count,
        no_vendor_parts_count=len(state.get("no_vendor_parts", [])),
        risk_summary=state.get("high_risk_parts", []),
        optimization_suggestions=state.get("optimization_suggestions", []),
        design_suggestions=state.get("design_suggestions", []),
        customer_risk_summary=customer_risk.get("summary", ""),
        ai_explanation=state.get("ai_explanation", ""),
        actions_taken=state.get("actions_taken", []),
    )

    actions = state.get("actions_taken", [])
    actions.append("Learning memory: vendor scores recalculated + run logged to DB")
    print("[learning_memory] Vendor scores updated, run persisted")
    return {"actions_taken": actions}


def decision_engine_node(state: AgentState) -> dict:
    """Formulates a human-readable executive explanation of all decisions."""
    shortages = state.get("shortages", [])
    vendor_options = state.get("vendor_options", {})
    high_risk = state.get("high_risk_parts", [])
    scenario_results = state.get("scenario_results", [])
    design_suggestions = state.get("design_suggestions", [])
    customer_risk = state.get("customer_risk", {})
    opt_suggestions = state.get("optimization_suggestions", [])

    lines = ["=" * 60, "SCIE Intelligence Engine -- Decision Rationale", "=" * 60]

    # Vendor choices
    lines.append("\n[VENDOR SELECTION]")
    for shortage in shortages:
        part_id = shortage["part_id"]
        opts = vendor_options.get(part_id, [])
        if opts:
            best = opts[0]
            lines.append(
                f"  * {shortage['part_number']}: Assigned to '{best['vendor_name']}' "
                f"(score={best['reliability_score']:.1f}, "
                f"lead={best['lead_time_days']}d, MOQ={best['moq']})"
            )
        else:
            lines.append(
                f"  * {shortage['part_number']}: !! NO VENDOR -- requires redesign"
            )

    # Risk summary
    if high_risk:
        lines.append(f"\n[HIGH-RISK PARTS ({len(high_risk)})]")
        for hr in high_risk:
            lines.append(
                f"  * {hr['part_number']} -- {hr['risk_level']} "
                f"(score={hr['risk_score']})"
            )

    # Scenario simulations
    if scenario_results:
        lines.append(f"\n[DISRUPTION SCENARIOS -- 14-day delay]")
        for sim in scenario_results:
            if "error" not in sim:
                lines.append(
                    f"  * {sim.get('part_number','?')}: production shift "
                    f"+{sim.get('production_shifted_days', 0):.1f} day(s) -- "
                    f"impact: {sim.get('impact_criticality','?')}"
                )

    # LLM design suggestions
    if design_suggestions:
        lines.append(f"\n[AI DESIGN SUGGESTIONS]")
        for sug in design_suggestions:
            lines.append(f"  {sug}")

    # Customer risk
    if customer_risk:
        lines.append(
            f"\n[CUSTOMER COMMITMENT RISK]: "
            f"{customer_risk.get('overall_risk','?')} "
            f"[{customer_risk.get('risk_tier','?')}]"
        )
        lines.append(f"  {customer_risk.get('summary','')}")

    # Cost optimisation
    if opt_suggestions:
        lines.append(f"\n[COST OPTIMISATIONS]")
        for opt in opt_suggestions:
            lines.append(f"  * {opt}")


    explanation = "\n".join(lines)

    actions = state.get("actions_taken", [])
    actions.append("Decision engine: executive rationale formulated")
    print("[decision_engine] Explanation generated")
    return {"ai_explanation": explanation, "actions_taken": actions}


def action_executor_node(state: AgentState) -> dict:
    """Creates RFQs autonomously for the top-ranked vendor of each short part."""
    db = next(get_db())
    shortages = state.get("shortages", [])
    vendor_options = state.get("vendor_options", {})
    actions = state.get("actions_taken", [])

    rfqs_created = 0
    for shortage in shortages:
        part_id = shortage["part_id"]
        opts = vendor_options.get(part_id, [])
        if opts:
            best = opts[0]
            email_draft = (
                f"Subject: Urgent RFQ — {shortage['part_number']}\n"
                f"Dear {best['vendor_name']} team,\n\n"
                f"We urgently require {int(shortage['shortage_amount'])} units of "
                f"{shortage['part_number']}. Please confirm availability, "
                f"lead time of {best['lead_time_days']} days, and unit price.\n\n"
                f"Regards,\nSCIE Procurement AI"
            )
            crud.create_rfq(db, best["vendor_id"], email_draft)
            rfqs_created += 1

    actions.append(f"Action executor: {rfqs_created} RFQ(s) auto-generated")
    print(f"[action_executor] {rfqs_created} RFQ(s) created")
    return {"actions_taken": actions}


# ---------------------------------------------------------------------------
# 4. Conditional routing functions
# ---------------------------------------------------------------------------

def route_after_inventory(state: AgentState) -> str:
    """Skip the rest of the pipeline if no shortages found."""
    if not state.get("shortages"):
        print("[router] No shortages — skipping to END")
        return "end_early"
    return "risk_analyzer"


def route_after_vendor_lookup(state: AgentState) -> str:
    """
    After vendor lookup we always run cost_optimizer.
    Scenario simulator and design_change are conditional extras.
    We chain: cost_optimizer -> (scenario?) -> (design?) -> customer_risk
    """
    return "cost_optimizer"


def route_after_cost_optimizer(state: AgentState) -> str:
    """Run scenario simulator only if there are high-risk parts."""
    if state.get("high_risk_parts"):
        return "scenario_simulator"
    # Skip simulator — go to design_change check
    if state.get("no_vendor_parts"):
        return "design_change"
    return "customer_risk"


def route_after_scenario(state: AgentState) -> str:
    """Run design_change only if parts have no vendor options."""
    if state.get("no_vendor_parts"):
        return "design_change"
    return "customer_risk"


def route_after_design_change(state: AgentState) -> str:
    return "customer_risk"


# ---------------------------------------------------------------------------
# 5. Compile Graph
# ---------------------------------------------------------------------------

workflow = StateGraph(AgentState)

# Register all nodes
workflow.add_node("bom_parser",         bom_parser_node)
workflow.add_node("inventory_check",    inventory_check_node)
workflow.add_node("risk_analyzer",      risk_analyzer_node)
workflow.add_node("vendor_lookup",      vendor_lookup_node)
workflow.add_node("cost_optimizer",     cost_optimizer_node)
workflow.add_node("scenario_simulator", scenario_simulator_node)
workflow.add_node("design_change",      design_change_node)
workflow.add_node("customer_risk",      customer_risk_node)
workflow.add_node("learning_memory",    learning_memory_node)
workflow.add_node("decision_engine",    decision_engine_node)
workflow.add_node("action_executor",    action_executor_node)

# Entry
workflow.set_entry_point("bom_parser")

# Fixed early edges
workflow.add_edge("bom_parser", "inventory_check")

# Conditional: skip entire pipeline if no shortages
workflow.add_conditional_edges(
    "inventory_check",
    route_after_inventory,
    {
        "risk_analyzer": "risk_analyzer",
        "end_early": END,
    },
)

# Risk -> vendor lookup (always)
workflow.add_edge("risk_analyzer", "vendor_lookup")

# Vendor lookup -> cost optimizer (always)
workflow.add_edge("vendor_lookup", "cost_optimizer")

# Cost optimizer -> scenario simulator OR design change OR customer risk
workflow.add_conditional_edges(
    "cost_optimizer",
    route_after_cost_optimizer,
    {
        "scenario_simulator": "scenario_simulator",
        "design_change":      "design_change",
        "customer_risk":      "customer_risk",
    },
)

# Scenario simulator -> design change OR customer risk
workflow.add_conditional_edges(
    "scenario_simulator",
    route_after_scenario,
    {
        "design_change":  "design_change",
        "customer_risk":  "customer_risk",
    },
)

# Design change -> customer risk (always)
workflow.add_edge("design_change", "customer_risk")

# Linear tail: customer_risk -> learning_memory -> decision_engine -> action_executor -> END
workflow.add_edge("customer_risk",   "learning_memory")
workflow.add_edge("learning_memory", "decision_engine")
workflow.add_edge("decision_engine", "action_executor")
workflow.add_edge("action_executor", END)

# Compile
scie_agent = workflow.compile()


# ---------------------------------------------------------------------------
# 6. Public entry point
# ---------------------------------------------------------------------------

def run_procurement_agent(bom_id: int) -> AgentState:
    """
    Run the full SCIE procurement agent for a given BOM ID.
    Returns the final AgentState with all computed fields populated.
    """
    initial_state: AgentState = {
        "bom_id": bom_id,
        "bom_data": {},
        "shortages": [],
        "high_risk_parts": [],
        "no_vendor_parts": [],
        "vendor_options": {},
        "scenario_results": [],
        "design_suggestions": [],
        "customer_risk": {},
        "optimization_suggestions": [],
        "ai_explanation": "",
        "actions_taken": [],
    }

    result = scie_agent.invoke(initial_state)
    return result
