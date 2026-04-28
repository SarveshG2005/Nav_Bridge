from typing import Dict, List, Optional, Any

import networkx as nx


# Global graph instance that can be initialized from outside this module
_ROUTE_GRAPH: Optional[nx.Graph] = None


def calculate_edge_weight(
    travel_time: float,
    cost: float,
    risk_score: float,
    alpha: float = 0.5,
    beta: float = 0.3,
    gamma: float = 0.2,
) -> float:
    """
    Compute the scalar edge weight as a weighted sum of
    travel time, risk score, and cost.

    weight = alpha * travel_time + beta * risk_score + gamma * cost
    """
    return alpha * float(travel_time) + beta * float(risk_score) + gamma * float(cost)


def build_route_graph(
    ports: List[str],
    routes: List[Dict[str, Any]],
    directed: bool = True,
) -> nx.Graph:
    """
    Build a NetworkX graph where:
      - Nodes represent ports
      - Edges represent routes with the following attributes:
        - travel_time
        - cost
        - risk_score
        - weight (combined metric from calculate_edge_weight)

    Args:
        ports: List of port identifiers (e.g., port codes or names)
        routes: List of route records. Each record should contain:
                - 'source': source port id
                - 'destination': destination port id
                - 'travel_time': travel time (numeric, e.g., hours)
                - 'cost': route cost (numeric)
                - 'risk_score': route risk score (numeric)
        directed: If True, create a directed graph; otherwise, undirected.

    Returns:
        A NetworkX Graph or DiGraph instance.
    """
    graph_cls = nx.DiGraph if directed else nx.Graph
    G = graph_cls()

    # Add ports as nodes
    for port in ports:
        G.add_node(port)

    # Add routes as weighted edges
    for route in routes:
        source = route.get("source")
        destination = route.get("destination")
        travel_time = route.get("travel_time")
        cost = route.get("cost")
        risk_score = route.get("risk_score")

        if (
            source is None
            or destination is None
            or travel_time is None
            or cost is None
            or risk_score is None
        ):
            raise ValueError(
                "Each route must have 'source', 'destination', 'travel_time', "
                "'cost', and 'risk_score'."
            )

        weight = calculate_edge_weight(travel_time, cost, risk_score)

        G.add_edge(
            source,
            destination,
            travel_time=float(travel_time),
            cost=float(cost),
            risk_score=float(risk_score),
            weight=weight,
        )

    return G


def set_route_graph(
    ports: List[str],
    routes: List[Dict[str, Any]],
    directed: bool = True,
) -> None:
    """
    Initialize the global route graph from port and route data.

    This should be called once during application startup / data load.
    """
    global _ROUTE_GRAPH
    _ROUTE_GRAPH = build_route_graph(ports, routes, directed=directed)


def find_best_route(
    source: str,
    destination: str,
    blocked_ports: Optional[List[str]] = None,
    alpha: float = 0.5,
    beta: float = 0.3,
    gamma: float = 0.2,
) -> Dict[str, Any]:
    """
    Find the best (lowest-weight) route between source and destination ports.

    Uses Dijkstra's algorithm on the route graph, where each edge weight is
    computed via calculate_edge_weight(travel_time, cost, risk_score,
    alpha, beta, gamma).

    Args:
        source: Source port identifier.
        destination: Destination port identifier.
        blocked_ports: Optional list of ports to treat as blocked/unavailable.
                       These ports will be removed from the graph before
                       computing the shortest path.
        alpha: Weighting factor for travel_time.
        beta: Weighting factor for risk_score.
        gamma: Weighting factor for cost.

    Returns:
        Dictionary with:
        - 'path': List of ports representing the best route.
        - 'total_weight': Total combined weight along the path.
        - 'total_travel_time': Total travel time along the path.

    Raises:
        ValueError: If the global route graph is not initialized.
        nx.NetworkXNoPath: If no path exists between source and destination.
        nx.NodeNotFound: If source/destination or blocked ports are not in the graph.
    """
    if _ROUTE_GRAPH is None:
        raise ValueError(
            "Route graph is not initialized. Call set_route_graph() first."
        )

    # Work on a copy so we don't mutate the global graph
    G = _ROUTE_GRAPH.copy()

    # Remove blocked ports if provided
    if blocked_ports:
        G.remove_nodes_from(blocked_ports)

    # Recalculate edge weights dynamically using the provided coefficients
    for u, v, data in G.edges(data=True):
        travel_time = data.get("travel_time")
        cost = data.get("cost", 0.0)
        risk_score = data.get("risk_score", 0.0)

        if travel_time is None:
            raise ValueError("Edge is missing required 'travel_time' attribute.")

        data["weight"] = calculate_edge_weight(
            travel_time=travel_time,
            cost=cost,
            risk_score=risk_score,
            alpha=alpha,
            beta=beta,
            gamma=gamma,
        )

    # Compute shortest path by the recalculated edge 'weight'
    path = nx.shortest_path(G, source=source, target=destination, weight="weight")
    total_weight = nx.shortest_path_length(
        G, source=source, target=destination, weight="weight"
    )

    # Also compute total_travel_time along the chosen path
    total_travel_time = 0.0
    for i in range(len(path) - 1):
        u, v = path[i], path[i + 1]
        edge_data = G.get_edge_data(u, v, default={})
        total_travel_time += float(edge_data.get("travel_time", 0.0))

    return {
        "path": path,
        "total_weight": float(total_weight),
        "total_travel_time": float(total_travel_time),
    }

