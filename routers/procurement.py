from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..db.database import get_db
from ..agents.langgraph_flow import run_procurement_agent

router = APIRouter(
    prefix="/procurement",
    tags=["procurement"]
)

@router.post("/run-agent/{bom_id}")
def run_autonomous_procurement_agent(bom_id: int, db: Session = Depends(get_db)):
    """
    Triggers the LangGraph autonomous intelligence engine.
    """
    try:
        final_state = run_procurement_agent(bom_id)
        return {
            "message": "Agent execution completed",
            "actions_taken": final_state.get("actions_taken", []),
            "shortages_found": len(final_state.get("shortages", [])),
            "ai_executive_explanation": final_state.get("ai_explanation", ""),
            "optimization_suggestions": final_state.get("optimization_suggestions", [])
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
