"""
LangGraph negotiation workflow.

Flow:
  start → collect_bids → evaluate_bids → [accept | reject | expire]
                                ↑__________________|  (retry loop)
"""
from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from meshroute.models.negotiation import Bid, Negotiation, NegotiationStatus
from meshroute.models.package import Package, PackageStatus


class NegotiationState(TypedDict):
    package: dict[str, Any]
    negotiation: dict[str, Any]
    bids: list[dict[str, Any]]
    routing_factor: float
    result: str
    retries: int


def _open_negotiation(state: NegotiationState) -> NegotiationState:
    neg = Negotiation(package_id=state["package"]["id"])
    return {**state, "negotiation": neg.model_dump(mode="json"), "result": "pending", "retries": 0}


def _collect_bids(state: NegotiationState) -> NegotiationState:
    # Bids are injected externally via the context; here we just pass through
    return state


def _evaluate_bids(state: NegotiationState) -> NegotiationState:
    neg = Negotiation(**state["negotiation"])
    pkg = Package(**state["package"])

    raw_bids = [Bid(**b) for b in state["bids"]]
    neg.bids = raw_bids

    if neg.is_expired:
        neg.status = NegotiationStatus.EXPIRED
        return {**state, "negotiation": neg.model_dump(mode="json"), "result": "expired"}

    best = neg.best_bid()
    if best is None:
        return {**state, "negotiation": neg.model_dump(mode="json"), "result": "no_bids", "retries": state["retries"] + 1}

    if best.price_eur <= pkg.budget_eur:
        neg.status = NegotiationStatus.ACCEPTED
        neg.winning_bid_id = best.id
        return {**state, "negotiation": neg.model_dump(mode="json"), "result": "accepted"}

    return {**state, "negotiation": neg.model_dump(mode="json"), "result": "rejected", "retries": state["retries"] + 1}


def _route_after_evaluation(state: NegotiationState) -> str:
    result = state["result"]
    retries = state["retries"]
    if result == "accepted":
        return "accept"
    if result == "expired" or retries >= 3:
        return "expire"
    return "retry"


def _accept_node(state: NegotiationState) -> NegotiationState:
    return {**state, "result": "accepted"}


def _expire_node(state: NegotiationState) -> NegotiationState:
    neg = Negotiation(**state["negotiation"])
    neg.status = NegotiationStatus.EXPIRED
    return {**state, "negotiation": neg.model_dump(mode="json"), "result": "expired"}


def build_negotiation_graph() -> StateGraph:
    graph = StateGraph(NegotiationState)

    graph.add_node("open_negotiation", _open_negotiation)
    graph.add_node("collect_bids", _collect_bids)
    graph.add_node("evaluate_bids", _evaluate_bids)
    graph.add_node("accept", _accept_node)
    graph.add_node("expire", _expire_node)

    graph.add_edge(START, "open_negotiation")
    graph.add_edge("open_negotiation", "collect_bids")
    graph.add_edge("collect_bids", "evaluate_bids")
    graph.add_conditional_edges(
        "evaluate_bids",
        _route_after_evaluation,
        {"accept": "accept", "expire": "expire", "retry": "collect_bids"},
    )
    graph.add_edge("accept", END)
    graph.add_edge("expire", END)

    return graph.compile()


negotiation_graph = build_negotiation_graph()
