from sqlalchemy.orm import Session

from app.agent.graph import create_workflow_graph
from app.agent.state import FreightBillWorkflowState


class FreightBillWorkflow:
    """Compatibility wrapper around the canonical LangGraph workflow."""

    def __init__(self, db: Session):
        self.db = db

    def build_graph(self):
        return create_workflow_graph(self.db)


__all__ = ["FreightBillWorkflow", "FreightBillWorkflowState"]
