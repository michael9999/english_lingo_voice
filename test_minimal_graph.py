#!/usr/bin/env python3
"""Test minimal LangGraph to understand state management"""

import asyncio
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from operator import add


class TestState(TypedDict):
    session_id: str
    count: Annotated[int, add]
    messages: Annotated[list, add_messages]
    current_message: str


async def node1(state: TestState) -> TestState:
    """First node - can access full state, returns partial update"""
    print(f"Node1: session_id={state['session_id']}, count={state.get('count', 0)}")

    # Return only the updates this node makes
    return {
        "count": 1,
        "current_message": "Hello from node1",
        "messages": [{"role": "assistant", "content": "Hello from node1"}]
    }


async def node2(state: TestState) -> TestState:
    """Second node - can still access session_id even though node1 didn't return it"""
    print(f"Node2: session_id={state['session_id']}, count={state.get('count', 0)}")

    return {
        "count": 1,  # Will be added to existing count
        "current_message": "Hello from node2",
        "messages": [{"role": "assistant", "content": "Hello from node2"}]
    }


async def test_minimal():
    """Test minimal LangGraph state management"""

    # Build graph
    workflow = StateGraph(TestState)
    workflow.add_node("node1", node1)
    workflow.add_node("node2", node2)

    workflow.set_entry_point("node1")
    workflow.add_edge("node1", "node2")
    workflow.add_edge("node2", END)

    graph = workflow.compile()

    # Initial state
    initial_state = {
        "session_id": "test-123",
        "count": 0,
        "messages": [],
        "current_message": ""
    }

    print("🧪 Testing Minimal LangGraph")
    print("=" * 40)

    try:
        result = await graph.ainvoke(initial_state)
        print("✅ LangGraph execution successful!")
        print(f"   Final session_id: {result['session_id']}")
        print(f"   Final count: {result['count']}")
        print(f"   Final message: {result['current_message']}")
        print(f"   Total messages: {len(result['messages'])}")

    except Exception as e:
        print(f"❌ LangGraph failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_minimal())