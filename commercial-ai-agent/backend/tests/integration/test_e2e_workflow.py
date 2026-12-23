"""Offline integration coverage for the current LangGraph workflow.

The executor is a deterministic test double; no model, database, email,
or calendar service is contacted by this test.
"""
from unittest.mock import MagicMock

from langgraph.checkpoint.memory import MemorySaver

from backend.agents.langgraph_orchestrator import LangGraphOrchestrator
from backend.execution.state_machine import ExecutionState


def test_graph_pauses_and_resumes_after_explicit_approval():
    orchestrator = LangGraphOrchestrator.__new__(LangGraphOrchestrator)
    orchestrator.checkpointer = MemorySaver()
    orchestrator._build_context = MagicMock(return_value="")
    orchestrator.prompt_engineer = MagicMock()
    orchestrator.prompt_engineer.analyze.return_value = {"actions": ["email.send"]}
    orchestrator.planner = MagicMock()
    arguments = {"to": "recipient@example.com", "subject": "Test"}
    orchestrator.planner.plan.return_value = {
        "steps": [
            {"id": 1, "tool": "email.send", "arguments": arguments, "depends_on": []}
        ]
    }
    orchestrator.response_agent = MagicMock()
    orchestrator.response_agent.generate_response.return_value = "Email sent."
    orchestrator.executor = MagicMock()

    def execute(execution_id, plan, state_machine, approved_step_ids, prior_results):
        if 1 not in approved_step_ids:
            state_machine.transition_to(ExecutionState.WAITING_APPROVAL)
            return {"step": 1, "tool": "email.send", "arguments": arguments, "results": {}}
        state_machine.transition_to(ExecutionState.COMPLETED)
        return {"results": {1: {"success": True, "data": {"sent": True}}}}

    orchestrator.executor.execute_plan.side_effect = execute
    graph = orchestrator._build_graph()
    config = {"configurable": {"thread_id": "offline-approval-test"}}
    state = graph.invoke(
        {"execution_id": "offline-approval-test", "user_input": "Send a test email", "approved_step_ids": []},
        config,
    )

    assert state["status"] == "waiting_approval"
    assert state["pending_approval"] == {"step": 1, "tool": "email.send", "arguments": arguments}
    assert orchestrator.executor.execute_plan.call_count == 1
    orchestrator.response_agent.generate_response.assert_not_called()

    graph.update_state(config, {"approved_step_ids": [1]})
    completed = graph.invoke(None, config)

    assert completed["status"] == "completed"
    assert completed["final_response"] == "Email sent."
    assert completed["results"][1]["data"]["sent"] is True
    assert orchestrator.executor.execute_plan.call_count == 2
    assert orchestrator.executor.execute_plan.call_args.kwargs["approved_step_ids"] == [1]
