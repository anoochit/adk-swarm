"""Swarm orchestration tools bound to a SwarmRegistry instance."""

from collections.abc import Callable
from typing import Any

from google.adk.runners import InMemoryRunner
from google.adk.tools import ToolContext
from google.genai import types as genai_types

from ..registry import SwarmRegistry


def create_orchestration_tools(registry: SwarmRegistry) -> list[Callable]:
    """Create spawn, list, and delegate tools bound to a SwarmRegistry."""

    def spawn_agent(
        name: str,
        role: str,
        instruction: str,
        tool_names: list[str] | None = None,
        persist: bool = True,
        tool_context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Creates a new specialist agent in the swarm dynamically at runtime.

        Args:
            name: Unique identifier for the agent (lowercase, e.g. 'security_auditor').
            role: Brief description of the agent's role and purpose.
            instruction: Detailed system instruction defining behaviors and expertise.
            tool_names: List of tool names from the catalog to equip this agent with.
            persist: If True, writes this agent config permanently to swarm/config/swarm_config.yaml.
        """
        try:
            agent = registry.spawn_runtime_agent(
                name=name,
                role=role,
                instruction=instruction,
                tool_names=tool_names or [],
                persist=persist,
            )
            # Update shared session state if context is present
            if tool_context and tool_context.session:
                workers = tool_context.session.state.get("swarm:workers", [])
                workers.append({"name": name, "role": role, "persisted": persist})
                tool_context.session.state["swarm:workers"] = workers

            def _tool_repr(t: Any) -> str:
                if hasattr(t, "name") and t.name:
                    return t.name
                if hasattr(t, "__name__"):
                    return t.__name__
                if "SkillToolset" in type(t).__name__:
                    return "skills"
                return str(t)

            return {
                "status": "success",
                "message": f"Successfully spawned agent '{name}' (persisted={persist}).",
                "agent": {
                    "name": agent.name,
                    "role": agent.description,
                    "tools": [_tool_repr(t) for t in agent.tools],
                },
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def list_swarm_agents(tool_context: ToolContext | None = None) -> dict[str, Any]:
        """Lists all agents currently available in the swarm along with their roles and tools."""
        return {
            "status": "success",
            "agents": registry.list_agents(),
        }

    async def delegate_to_agent(
        agent_name: str,
        task_prompt: str,
        tool_context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Dispatches a subtask to an existing swarm agent and returns its output.

        Args:
            agent_name: The name of the registered agent to execute the task.
            task_prompt: The detailed prompt/instructions for the task.
        """
        agent = registry.get_agent(agent_name)
        if not agent:
            return {
                "status": "error",
                "message": f"Agent '{agent_name}' not found. Available agents: {list(registry.agents.keys())}",
            }

        try:
            runner = InMemoryRunner(agent=agent, app_name=f"swarm_task_{agent_name}")
            if (
                tool_context
                and hasattr(tool_context, "_invocation_context")
                and tool_context._invocation_context.artifact_service
            ):
                runner.artifact_service = tool_context._invocation_context.artifact_service

            await runner.session_service.create_session(
                app_name=f"swarm_task_{agent_name}",
                user_id="swarm_coordinator",
                session_id=f"session_{agent_name}",
            )
            new_message = genai_types.Content(
                role="user",
                parts=[genai_types.Part(text=task_prompt)],
            )
            response_chunks = []

            async for event in runner.run_async(
                user_id="swarm_coordinator",
                session_id=f"session_{agent_name}",
                new_message=new_message,
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if getattr(part, "text", None):
                            response_chunks.append(part.text)

            output_text = "".join(response_chunks).strip()
            return {
                "status": "success",
                "agent": agent_name,
                "output": output_text or "Task executed with no direct text response.",
            }
        except Exception as e:
            return {
                "status": "error",
                "agent": agent_name,
                "message": f"Failed executing task on agent '{agent_name}': {e!s}",
            }

    return [spawn_agent, list_swarm_agents, delegate_to_agent]
