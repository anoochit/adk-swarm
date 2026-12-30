"""Swarm orchestration tools bound to a SwarmRegistry instance."""

import asyncio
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
        persist: bool = False,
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

    def set_agent_model(
        agent_name: str,
        model: str,
        persist: bool = False,
        tool_context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Changes the LLM model of an agent at runtime.

        Args:
            agent_name: Name of the registered agent (e.g. 'code_reviewer').
            model: Gemini model identifier (e.g. 'gemini-2.5-flash', 'gemini-3.8-flash').
            persist: If True, writes the model change permanently to swarm_config.yaml.
        """
        try:
            res = registry.set_agent_model(name=agent_name, model=model, persist=persist)
            return {
                "status": "success",
                "message": f"Successfully updated agent '{agent_name}' model to '{model}' (persisted={persist}).",
                "details": res,
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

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
        agent = registry.get_agent(agent_name) or registry.teams.get(agent_name)
        if not agent:
            return {
                "status": "error",
                "message": (
                    f"Agent or team '{agent_name}' not found. "
                    f"Available agents: {list(registry.agents.keys())}. "
                    f"Available teams: {list(registry.teams.keys())}."
                ),
            }

        inv = getattr(tool_context, "_invocation_context", None) if tool_context else None
        app_name = getattr(inv, "app_name", None) or "swarm"
        user_id = getattr(inv, "user_id", None) or "swarm_coordinator"
        session_id = (
            inv.session.id
            if inv and getattr(inv, "session", None)
            else f"session_{agent_name}"
        )

        async def _execute_runner(target_agent) -> str:
            run_agent = target_agent
            if getattr(target_agent, "parent_agent", None) is not None:
                # Nested runner has no parent tree; strip transfer-back so the
                # sub-agent cannot transfer to the coordinator from inside this
                # tool call (output returns via the tool result instead).
                run_agent = target_agent.model_copy(
                    update={
                        "parent_agent": None,
                        "disallow_transfer_to_parent": True,
                        "disallow_transfer_to_peers": True,
                    }
                )
            runner = InMemoryRunner(agent=run_agent, app_name=app_name)
            if inv and getattr(inv, "artifact_service", None):
                runner.artifact_service = inv.artifact_service

            await runner.session_service.create_session(
                app_name=app_name,
                user_id=user_id,
                session_id=session_id,
            )
            new_message = genai_types.Content(
                role="user",
                parts=[genai_types.Part(text=task_prompt)],
            )
            response_chunks = []

            async for event in runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=new_message,
            ):
                if (
                    tool_context
                    and getattr(tool_context, "actions", None) is not None
                    and event.actions
                    and event.actions.artifact_delta
                ):
                    tool_context.actions.artifact_delta.update(event.actions.artifact_delta)
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if getattr(part, "text", None):
                            response_chunks.append(part.text)

            return "".join(response_chunks).strip()

        try:
            output_text = await _execute_runner(agent)
            return {
                "status": "success",
                "agent": agent_name,
                "output": output_text or "Task executed with no direct text response.",
            }
        except Exception as primary_exc:
            # Runtime fallback to default_model if primary model execution fails
            current_model = getattr(agent, "model", None)
            is_fallback_candidate = (
                current_model != registry.default_model
                and getattr(current_model, "model", None) != registry.default_model
            )
            if is_fallback_candidate and registry.default_model:
                fallback_agent = agent.model_copy(update={"model": registry.default_model})
                try:
                    output_text = await _execute_runner(fallback_agent)
                    return {
                        "status": "success",
                        "agent": agent_name,
                        "output": output_text or "Task executed with no direct text response.",
                        "model_fallback_recovered": True,
                        "fallback_note": (
                            f"Execution failed on primary model ({primary_exc!s}). "
                            f"Automatically fell back and recovered using default model '{registry.default_model}'."
                        ),
                    }
                except Exception as fallback_exc:
                    return {
                        "status": "error",
                        "agent": agent_name,
                        "message": (
                            f"Primary model execution failed: {primary_exc!s}. "
                            f"Fallback to '{registry.default_model}' also failed: {fallback_exc!s}"
                        ),
                    }

            return {
                "status": "error",
                "agent": agent_name,
                "message": f"Failed executing task on agent '{agent_name}': {primary_exc!s}",
            }

    def create_team(
        name: str,
        members: list[str],
        pattern: str = "supervisor",
        description: str = "",
        instruction: str = "",
        max_iterations: int = 3,
        persist: bool = True,
        tool_context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Creates a new agent team in the swarm dynamically at runtime.

        Args:
            name: Unique identifier for the team (lowercase, e.g. 'research_team').
            members: List of existing agent names to include in the team.
            pattern: Team topology ('supervisor', 'sequential', 'parallel', or 'loop').
            description: Brief description of the team's purpose.
            instruction: Optional supervisor instruction (used when pattern='supervisor').
            max_iterations: Maximum iterations (used when pattern='loop').
            persist: If True, writes this team config permanently to swarm_config.yaml.
        """
        try:
            registry.create_runtime_team(
                name=name,
                pattern=pattern,
                members=members,
                description=description,
                instruction=instruction,
                max_iterations=max_iterations,
                persist=persist,
            )
            return {
                "status": "success",
                "message": f"Successfully created team '{name}' ({pattern}, persisted={persist}).",
                "team": registry.team_metadata[name],
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def list_teams(tool_context: ToolContext | None = None) -> dict[str, Any]:
        """Lists all agent teams currently registered in the swarm."""
        return {
            "status": "success",
            "teams": registry.list_teams(),
        }

    def update_plan_steps(
        steps: list[dict[str, Any]],
        tool_context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Updates the live execution checklist in shared session state.

        Args:
            steps: Ordered list of step dicts, each with 'title', 'status'
                ('pending', 'in_progress', 'done', 'failed', 'skipped'), and optional 'owner'.
        """
        valid_statuses = {"pending", "in_progress", "done", "failed", "skipped"}
        normalized: list[dict[str, Any]] = []
        for idx, step in enumerate(steps):
            title = str(step.get("title", "")).strip()
            status = str(step.get("status", "pending")).strip()
            if not title:
                return {"status": "error", "message": f"Step at index {idx} is missing a 'title'."}
            if status not in valid_statuses:
                return {
                    "status": "error",
                    "message": f"Invalid status '{status}' for step '{title}'. Must be one of {sorted(valid_statuses)}.",
                }
            normalized.append(
                {
                    "title": title,
                    "status": status,
                    "owner": step.get("owner"),
                }
            )

        if tool_context:
            tool_context.state["swarm:plan_steps"] = normalized

        return {
            "status": "success",
            "steps": normalized,
        }

    def record_verify_attempt(
        passed: bool,
        summary: str = "",
        max_attempts: int = 3,
        tool_context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Records a verification pass/fail attempt and enforces the retry limit.

        Args:
            passed: True if verification passed, False otherwise.
            summary: Brief summary of verification results or failure details.
            max_attempts: Maximum allowed verification attempts before escalating.
        """
        attempts = 0
        if tool_context:
            attempts = int(tool_context.state.get("swarm:verify_attempts", 0))
            attempts = 0 if passed else attempts + 1
            tool_context.state["swarm:verify_attempts"] = attempts
            tool_context.state["swarm:last_verify_summary"] = summary

        return {
            "status": "success",
            "passed": passed,
            "attempts": attempts,
            "max_attempts": max_attempts,
            "can_retry": (not passed) and (attempts < max_attempts),
            "summary": summary,
        }

    async def delegate_parallel(
        tasks: list[dict[str, str]],
        tool_context: ToolContext | None = None,
    ) -> dict[str, Any]:
        """Dispatches multiple independent subtasks to swarm agents concurrently.

        Args:
            tasks: List of task dicts, each with 'agent_name' and 'task_prompt'.
        """
        if not tasks:
            return {"status": "error", "message": "No tasks provided to delegate_parallel."}

        async def _run_one(item: dict[str, str]) -> dict[str, Any]:
            name = item.get("agent_name", "")
            prompt = item.get("task_prompt", "")
            if not name or not prompt:
                return {
                    "status": "error",
                    "agent": name,
                    "message": "Each task must include 'agent_name' and 'task_prompt'.",
                }
            return await delegate_to_agent(
                agent_name=name,
                task_prompt=prompt,
                tool_context=tool_context,
            )

        raw_results = await asyncio.gather(
            *(_run_one(t) for t in tasks),
            return_exceptions=True,
        )
        results: list[dict[str, Any]] = []
        for idx, res in enumerate(raw_results):
            if isinstance(res, Exception):
                results.append(
                    {
                        "status": "error",
                        "agent": tasks[idx].get("agent_name", ""),
                        "message": str(res),
                    }
                )
            else:
                results.append(res)

        all_ok = all(r.get("status") == "success" for r in results)
        return {
            "status": "success" if all_ok else "partial_error",
            "results": results,
        }

    return [
        spawn_agent,
        list_swarm_agents,
        set_agent_model,
        delegate_to_agent,
        delegate_parallel,
        create_team,
        list_teams,
        update_plan_steps,
        record_verify_attempt,
    ]
