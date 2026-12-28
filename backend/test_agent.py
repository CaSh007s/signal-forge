"""Run a manual smoke check against the configured research providers."""

import asyncio


async def run_test() -> None:
    from app.agent.graph import app as agent_graph
    from app.agent.state import AgentState
    from langchain_core.messages import HumanMessage

    print("Initializing SignalForge Agent...")
    inputs: AgentState = {
        "messages": [HumanMessage(content="Analyze this company/ticker: TSLA")],
    }
    report_preview: str | None = None

    async for update in agent_graph.astream(inputs, stream_mode="updates"):
        for node_name, state_update in update.items():
            print(f"Node '{node_name}' finished.")
            if node_name == "agent":
                report_preview = str(state_update["messages"][-1].content)[:500]

    if report_preview is None:
        raise RuntimeError("The agent completed without generating a report.")

    print("\n--- FINAL REPORT PREVIEW ---\n")
    print(report_preview)


if __name__ == "__main__":
    asyncio.run(run_test())
