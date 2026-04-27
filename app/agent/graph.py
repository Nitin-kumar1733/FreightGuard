"""Workflow graph definition."""

from typing import Literal
from langgraph.graph import StateGraph, START, END
from sqlalchemy.orm import Session

from app.agent.state import FreightBillWorkflowState
from app.agent import nodes
from app.core.logging import get_logger

logger = get_logger(__name__)


class CompiledWorkflowGraph:
    def __init__(self, initial_graph, resume_graph):
        self.initial_graph = initial_graph
        self.resume_graph = resume_graph

    def invoke(self, state: FreightBillWorkflowState, config=None) -> FreightBillWorkflowState:
        if state.get("current_node") == "resume_from_review":
            return self.resume_graph.invoke(state, config=config)
        return self.initial_graph.invoke(state, config=config)

    async def ainvoke(self, state: FreightBillWorkflowState, config=None) -> FreightBillWorkflowState:
        if state.get("current_node") == "resume_from_review":
            return await self.resume_graph.ainvoke(state, config=config)
        return await self.initial_graph.ainvoke(state, config=config)


def create_workflow_graph(db: Session) -> CompiledWorkflowGraph:
    initial = StateGraph(FreightBillWorkflowState)
    initial.add_node("match_carrier", lambda state: nodes.match_carrier_node(state, db))
    initial.add_node("match_contract", lambda state: nodes.match_contract_node(state, db))
    initial.add_node("match_shipment", lambda state: nodes.match_shipment_node(state, db))
    initial.add_node("validate", lambda state: nodes.validate_node(state, db))
    initial.add_node("score_confidence", lambda state: nodes.score_confidence_node(state, db))
    initial.add_node("decide", lambda state: nodes.decide_node(state, db))
    initial.add_node("await_review", lambda state: nodes.await_review_node(state, db))
    initial.add_node("finalize", lambda state: nodes.finalize_node(state, db))

    initial.add_edge(START, "match_carrier")
    initial.add_edge("match_carrier", "match_contract")
    initial.add_edge("match_contract", "match_shipment")
    initial.add_edge("match_shipment", "validate")
    initial.add_edge("validate", "score_confidence")
    initial.add_edge("score_confidence", "decide")

    def decide_next(state: FreightBillWorkflowState) -> Literal["await_review", "finalize"]:
        if state.get("needs_review", False):
            return "await_review"
        return "finalize"

    initial.add_conditional_edges(
        "decide",
        decide_next,
        {
            "await_review": "await_review",
            "finalize": "finalize",
        },
    )
    initial.add_edge("await_review", END)
    initial.add_edge("finalize", END)

    resume = StateGraph(FreightBillWorkflowState)
    resume.add_node("resume_from_review", lambda state: nodes.resume_from_review_node(state, db))
    resume.add_node("apply_modifications", lambda state: nodes.apply_modifications_node(state, db))
    resume.add_node("finalize", lambda state: nodes.finalize_node(state, db))

    resume.add_edge(START, "resume_from_review")

    def resume_next(state: FreightBillWorkflowState) -> Literal["apply_modifications", "finalize"]:
        if state.get("human_decision") == "modify" and state.get("modifications"):
            return "apply_modifications"
        return "finalize"

    resume.add_conditional_edges(
        "resume_from_review",
        resume_next,
        {
            "apply_modifications": "apply_modifications",
            "finalize": "finalize",
        },
    )
    resume.add_edge("apply_modifications", "finalize")
    resume.add_edge("finalize", END)

    logger.info("Workflow graphs created and compiled")
    return CompiledWorkflowGraph(
        initial.compile(),
        resume.compile(),
    )


def should_interrupt(state: FreightBillWorkflowState) -> bool:
    return state.get("interrupted", False)