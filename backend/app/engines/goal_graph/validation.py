"""Goal-local DAG invariants for proposed and persisted plans."""
import networkx as nx


def validated_dag(edges: dict[str, list[str]]) -> nx.DiGraph:
    graph = nx.DiGraph()
    graph.add_nodes_from(edges)
    for task, parents in edges.items():
        if len(set(parents)) != len(parents):
            raise ValueError("Duplicate prerequisite")
        for parent in parents:
            if parent == task or parent not in edges:
                raise ValueError("Invalid prerequisite")
            graph.add_edge(parent, task)
    if not nx.is_directed_acyclic_graph(graph):
        raise ValueError("Circular dependencies")
    return graph


def validate_graph(edges: dict[str, list[str]]) -> list[str]:
    return list(nx.lexicographical_topological_sort(validated_dag(edges)))
