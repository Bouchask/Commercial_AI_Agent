"""Offline vertical-slice regression tests for the current execution engine."""
from unittest.mock import MagicMock, patch

import pytest

from backend.agents.langgraph_orchestrator import LangGraphOrchestrator
from backend.execution.executor_improved import ExecutionEngine
from backend.execution.state_machine import ExecutionState, StateMachine


def test_mvp_vertical_slice():
    """Dependent tool calls receive the previous tool's typed result."""
    client = MagicMock()
    client.invoke.side_effect = [{"id": 42}, {"quote_id": "Q-001"}]
    engine = ExecutionEngine(client)
    plan = {
        "steps": [
            {"id": 1, "tool": "db.find_or_create_client", "arguments": {"name": "Example Company"}},
            {"id": 2, "tool": "db.create_quote", "arguments": {"client_id": "{{step1.id}}"}, "depends_on": [1]},
        ]
    }
    state = StateMachine()
    with patch("backend.execution.executor_improved.registry") as registry, \
         patch.object(engine, "_validate_tool_result"):
        registry.get_tool.return_value.requires_approval = False
        result = engine.execute_plan("offline-mvp", plan, state)

    assert result["status"] == "completed"
    assert state.current_state == ExecutionState.COMPLETED
    assert result["results"][2]["data"]["quote_id"] == "Q-001"
    assert client.invoke.call_count == 2
    assert client.invoke.call_args_list[1].args == ("db.create_quote", {"client_id": 42})


@pytest.mark.parametrize("operation", ["request", "approval"])
def test_unauthenticated_workflows_are_rejected(operation):
    """Unauthenticated requests must fail before touching the graph or database."""
    orchestrator = LangGraphOrchestrator.__new__(LangGraphOrchestrator)
    with pytest.raises(PermissionError, match="Authenticated user is required"):
        if operation == "request":
            orchestrator.process_request("Create a quote")
        else:
            orchestrator.process_approval("thread", 1, True)
