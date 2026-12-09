from langgraph.graph import END, START, StateGraph

from app.graph.llm import GraphDeps
from app.multiagent.agents import make_agents
from app.multiagent.state import EstimationState
from app.multiagent.supervisor import supervisor
from app.multiagent.tools import ToolBox

SPECIALISTS = ["requirements_extractor", "budget_searcher", "estimate_generator", "coherence_validator"]


def build_multiagent_graph(checkpointer, deps: GraphDeps, tools: ToolBox, confidence_threshold: float):
    agents = make_agents(deps, tools, confidence_threshold)
    builder = StateGraph(EstimationState)
    builder.add_node("supervisor", supervisor)
    for name in [*SPECIALISTS, "human_review_gate", "finalize"]:
        builder.add_node(name, agents[name])
    builder.add_edge(START, "supervisor")
    for name in SPECIALISTS:
        builder.add_edge(name, "supervisor")  # every specialist reports back to the supervisor
    # supervisor and human_review_gate route with Command(goto=...), so they have no static outgoing edges.
    builder.add_edge("finalize", END)
    return builder.compile(checkpointer=checkpointer)
