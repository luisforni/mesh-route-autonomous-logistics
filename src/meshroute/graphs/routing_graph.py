"""
LangGraph routing workflow.

Determines the optimal multi-hop path for a package through hubs and vehicles.
Flow: start → assess_package → find_direct → [done | find_via_hub → assign_hub → done]
"""
from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from meshroute.models.geo import GeoPoint
from meshroute.tools.geo_tools import find_nearest_hub, haversine_km


class RoutingState(TypedDict):
    package_id: str
    origin: dict[str, float]
    destination: dict[str, float]
    available_hubs: list[dict[str, Any]]
    direct_vehicle_id: str | None
    direct_distance_km: float
    via_hub_id: str | None
    route_type: str
    total_distance_km: float


def _assess_package(state: RoutingState) -> RoutingState:
    o = GeoPoint(**state["origin"])
    d = GeoPoint(**state["destination"])
    direct = haversine_km(o, d)
    return {**state, "direct_distance_km": round(direct, 2)}


def _check_direct_feasibility(state: RoutingState) -> str:
    if state["direct_vehicle_id"] and state["direct_distance_km"] < 50:
        return "direct"
    return "via_hub"


def _assign_direct(state: RoutingState) -> RoutingState:
    return {**state, "route_type": "direct", "total_distance_km": state["direct_distance_km"]}


def _find_via_hub(state: RoutingState) -> RoutingState:
    o = GeoPoint(**state["origin"])
    nearest = find_nearest_hub.invoke({
        "vehicle_lat": o.lat,
        "vehicle_lon": o.lon,
        "hubs": state["available_hubs"],
    })
    if nearest is None:
        return {**state, "route_type": "direct", "total_distance_km": state["direct_distance_km"]}

    hub_pos = GeoPoint(**nearest["position"])
    d = GeoPoint(**state["destination"])
    dist_to_hub = haversine_km(o, hub_pos)
    dist_hub_to_dest = haversine_km(hub_pos, d)
    total = round(dist_to_hub + dist_hub_to_dest, 2)

    return {
        **state,
        "via_hub_id": nearest["id"],
        "route_type": "via_hub",
        "total_distance_km": total,
    }


def build_routing_graph() -> StateGraph:
    graph = StateGraph(RoutingState)

    graph.add_node("assess_package", _assess_package)
    graph.add_node("assign_direct", _assign_direct)
    graph.add_node("find_via_hub", _find_via_hub)

    graph.add_edge(START, "assess_package")
    graph.add_conditional_edges(
        "assess_package",
        _check_direct_feasibility,
        {"direct": "assign_direct", "via_hub": "find_via_hub"},
    )
    graph.add_edge("assign_direct", END)
    graph.add_edge("find_via_hub", END)

    return graph.compile()


routing_graph = build_routing_graph()
