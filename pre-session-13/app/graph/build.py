from langgraph.graph import END, START, StateGraph

from app.graph.llm import GraphDeps
from app.graph.nodes import make_nodes, route_after_validation
from app.graph.state import EstimationState


def build_graph(checkpointer, deps: GraphDeps):
    nodes = make_nodes(deps)
    builder = StateGraph(EstimationState)
    for name, function in nodes.items():
        builder.add_node(name, function)
    builder.add_edge(START, "extract_requirements")
    builder.add_edge("extract_requirements", "classify_components")
    builder.add_edge("classify_components", "search_budgets")  # sequential for now
    builder.add_edge("search_budgets", "generate_estimate")
    builder.add_edge("generate_estimate", "validate_and_consolidate")
    # Level 3: a failed validation ends in a review state instead of going straight to END.
    builder.add_conditional_edges(
        "validate_and_consolidate", route_after_validation, {"flag_for_review": "flag_for_review", "__end__": END}
    )
    builder.add_edge("flag_for_review", END)
    return builder.compile(checkpointer=checkpointer)
