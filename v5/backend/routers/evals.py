"""
Evals router — serves cost, trace, and eval result data to the frontend dashboard.
All endpoints require staff role.
"""
from fastapi import APIRouter, Depends
from dependencies import require_role
from models.user import User
from services import cost_service, trace_service

router = APIRouter()


@router.get("/costs")
def get_costs(current_user: User = Depends(require_role("staff"))):
    return cost_service.cost_summary()


@router.get("/traces")
def get_traces(current_user: User = Depends(require_role("staff"))):
    return trace_service.get_all_traces()


@router.get("/results")
def get_eval_results(current_user: User = Depends(require_role("staff"))):
    """
    Returns the latest eval results (populated by running eval_suite.py).
    Falls back to empty list if no evals have been run yet.
    """
    from pathlib import Path
    import json
    report_path = Path(__file__).parent.parent / "evals" / "eval_results_cache.json"
    if report_path.exists():
        return json.loads(report_path.read_text())
    return []


@router.delete("/costs/reset")
def reset_costs(current_user: User = Depends(require_role("staff"))):
    cost_service.reset()
    return {"status": "reset"}
