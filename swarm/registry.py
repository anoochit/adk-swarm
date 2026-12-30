"""
ADK Agent Swarm Registry and Dynamic Agent Factory.
Manages pre-defined agents loaded from configuration and dynamic agents created at runtime.
Supports permanent persistence of dynamic agents into YAML configuration files.
"""
import json
import logging
from pathlib import Path
from typing import Any
import yaml
from google.adk.agents import Agent, BaseAgent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.code_executors import UnsafeLocalCodeExecutor
from google.adk.models import FallbackModel
from google.adk.skills import load_skills_from_dir
from google.adk.tools.skill_toolset import SkillToolset

from .context_guard import before_model_guard, on_model_error_guard

try:
    from mcp import StdioServerParameters
    from google.adk.tools import McpToolset
    from google.adk.tools.mcp_tool.mcp_session_manager import (
        SseConnectionParams,
        StdioConnectionParams,
        StreamableHTTPConnectionParams,
    )
    from google.adk.tools.mcp_tool.mcp_toolset import _set_allow_config_stdio_servers
    HAS_MCP = True
except ImportError:
    McpToolset = None
    HAS_MCP = False

logger = logging.getLogger(__name__)


DEFAULT_MCP_STDIO_TIMEOUT = 60.0
DEFAULT_MCP_HTTP_TIMEOUT = 30.0

DEFAULT_ARTIFACT_TOOLS = [
    "save_artifact",
    "load_artifact",
    "list_artifacts",
]

# Appended to every dynamically spawned agent's instruction (unless the
# coordinator already wrote it) so spawned agents know to persist deliverables.
DEFAULT_ARTIFACT_INSTRUCTION = (
    "Always persist your final outputs, deliverables, and reports as versioned "
    "session artifacts using `save_artifact`. Use `load_artifact` "
    "and `list_artifacts` to manage existing files."
)


class SwarmRegistry:
    def __init__(
        self,
        default_model: str = "gemini-3.8-flash",
        fallback_models: list[str] | None = None,
        auto_fallback: bool = True,
    ):
        self.default_model = default_model
        self.fallback_models = fallback_models or [default_model]
        self.auto_fallback = auto_fallback
        self.agents: dict[str, Agent] = {}
        self.teams: dict[str, BaseAgent] = {}
        self.team_metadata: dict[str, dict[str, Any]] = {}
        self.commands: dict[str, dict[str, Any]] = {}
        self.tool_catalog: dict[str, Any] = {}
        self.mcp_toolsets: dict[str, Any] = {}
        self.root_agent_name: str | None = None
        self.config_metadata: dict[str, Any] = {}
        self.config_path: str | None = None

    def _resolve_agent_model(
        self,
        primary_model: str,
        fallback_models: list[str] | None = None,
    ) -> Any:
        """Constructs a FallbackModel if fallback models are configured, otherwise returns primary_model string.

        If fallback_models is not explicitly provided, and auto_fallback is enabled,
        and the primary model differs from default_model, default_model is automatically
        configured as the fallback.
        """
        fallbacks = list(fallback_models) if fallback_models is not None else None
        if fallbacks is None and self.auto_fallback:
            if primary_model != self.default_model:
                fallbacks = [self.default_model]
            elif len(self.fallback_models) > 1 or (
                self.fallback_models and self.fallback_models[0] != primary_model
            ):
                fallbacks = [m for m in self.fallback_models if m != primary_model]

        if fallbacks:
            chain = [primary_model]
            for fb in fallbacks:
                if fb not in chain:
                    chain.append(fb)
            if len(chain) > 1:
                try:
                    return FallbackModel(models=chain)
                except Exception as e:
                    logger.warning(
                        f"[SwarmRegistry] Could not initialize FallbackModel for {chain}: {e}"
                    )
                    return primary_model
        return primary_model

    def register_tool(self, name: str, tool_fn_or_obj: Any) -> None:
        """Register a tool in the catalog available to be assigned to agents."""
        self.tool_catalog[name] = tool_fn_or_obj

    def register_tools(self, tools_dict: dict[str, Any]) -> None:
        """Register multiple tools at once."""
        self.tool_catalog.update(tools_dict)

    def load_skills_toolset(self, skills_dir: str | Path = "skills") -> SkillToolset | None:
        """Discovers and loads agent skills from the given directory into a SkillToolset.

        Registers the toolset under the name 'skills' in the tool catalog.
        """
        p = Path(skills_dir).resolve()
        if not p.exists() or not p.is_dir():
            return None

        # Check if directory contains any skill subdirectories with SKILL.md
        has_skills = any(child.is_dir() and (child / "SKILL.md").exists() for child in p.iterdir())
        if not has_skills:
            return None

        try:
            skills = load_skills_from_dir(p)
            toolset = SkillToolset(skills=skills, code_executor=UnsafeLocalCodeExecutor())
            self.register_tool("skills", toolset)
            return toolset
        except Exception as e:
            print(f"[SwarmRegistry] Warning: Failed to load skills from '{p}': {e}")
            return None

    def load_mcp_toolsets(self, mcp_config_path: str | Path = "config/mcp.json") -> dict[str, Any]:
        """Discovers and loads MCP server configurations into McpToolsets.

        Supports standard `mcpServers` format (JSON or YAML).
        Registers toolsets in self.tool_catalog as 'mcp_<server_name>' and '<server_name>'.
        """
        p = Path(mcp_config_path).resolve()
        if not p.exists() or not p.is_file():
            return {}

        if not HAS_MCP:
            logger.warning("[SwarmRegistry] MCP support requested but 'mcp' dependency is not available.")
            return {}

        try:
            with open(p, "r", encoding="utf-8") as f:
                if p.suffix.lower() == ".json":
                    data = json.load(f) or {}
                else:
                    data = yaml.safe_load(f) or {}
        except Exception as e:
            logger.warning(f"[SwarmRegistry] Failed to parse MCP config '{p}': {e}")
            return {}

        servers = data.get("mcpServers") or data.get("mcp_servers") or data.get("servers") or {}
        if not isinstance(servers, dict):
            return {}

        # Allow local stdio servers declared in config
        _set_allow_config_stdio_servers(True)

        loaded: dict[str, Any] = {}
        for server_name, srv in servers.items():
            if not isinstance(srv, dict):
                continue
            if srv.get("disabled", False):
                continue
            try:
                connection_params = None
                if "url" in srv or "endpoint" in srv:
                    timeout = float(srv.get("timeout", DEFAULT_MCP_HTTP_TIMEOUT))
                    url = srv.get("url") or srv.get("endpoint")
                    transport = srv.get("transport", "sse").lower()
                    headers = srv.get("headers")
                    if transport in ("streamable_http", "http"):
                        connection_params = StreamableHTTPConnectionParams(url=url, headers=headers, timeout=timeout)
                    else:
                        connection_params = SseConnectionParams(url=url, headers=headers, timeout=timeout)
                elif "command" in srv:
                    timeout = float(srv.get("timeout", DEFAULT_MCP_STDIO_TIMEOUT))
                    command = srv["command"]
                    args = srv.get("args") or []
                    env = srv.get("env")
                    connection_params = StdioConnectionParams(
                        server_params=StdioServerParameters(command=command, args=args, env=env),
                        timeout=timeout,
                    )
                else:
                    logger.warning(f"[SwarmRegistry] Server '{server_name}' has neither 'command' nor 'url'. Skipping.")
                    continue

                toolset = McpToolset(
                    connection_params=connection_params,
                    tool_filter=srv.get("tool_filter") or srv.get("tools"),
                    tool_name_prefix=srv.get("tool_name_prefix"),
                    use_mcp_resources=srv.get("use_mcp_resources", False),
                )

                # Register in catalog
                catalog_key = f"mcp_{server_name}"
                self.register_tool(catalog_key, toolset)
                if server_name not in self.tool_catalog:
                    self.register_tool(server_name, toolset)

                self.mcp_toolsets[server_name] = toolset
                loaded[server_name] = toolset
            except Exception as e:
                logger.warning(f"[SwarmRegistry] Failed to initialize MCP server '{server_name}': {e}")

        return loaded

    async def close_mcp_toolsets(self) -> None:
        """Closes all active MCP toolset sessions."""
        for name, toolset in self.mcp_toolsets.items():
            try:
                await toolset.close()
            except Exception as e:
                logger.warning(f"[SwarmRegistry] Error closing MCP toolset '{name}': {e}")

    def load_from_config(self, config_path: str) -> Agent:
        """Loads swarm and agents specification from a YAML or JSON configuration file."""
        self.config_path = str(Path(config_path).resolve())
        with open(self.config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        swarm_cfg = data.get("swarm", {})
        self.default_model = swarm_cfg.get("default_model", self.default_model)
        if "fallback_models" in swarm_cfg:
            self.fallback_models = swarm_cfg.get("fallback_models") or [self.default_model]
        elif self.default_model not in self.fallback_models:
            self.fallback_models = [self.default_model]
        self.auto_fallback = swarm_cfg.get("auto_fallback", self.auto_fallback)
        self.token_saver = bool(swarm_cfg.get("token_saver", False))
        self.config_metadata = swarm_cfg

        agents_data = data.get("agents", [])
        root_agent = None

        for item in agents_data:
            name = item["name"]
            tool_names = item.get("tools", [])
            resolved_tools = [self.tool_catalog[t] for t in tool_names if t in self.tool_catalog]

            primary_model = item.get("model", self.default_model)
            agent_fallbacks = item.get("fallback_models")
            resolved_model = self._resolve_agent_model(primary_model, agent_fallbacks)

            thinking_budget = item.get("thinking_budget")
            if thinking_budget is None and self.token_saver:
                thinking_budget = 0
            gen_config = None
            if thinking_budget is not None:
                from google.genai import types as genai_types

                gen_config = genai_types.GenerateContentConfig(
                    thinking_config=genai_types.ThinkingConfig(
                        thinking_budget=int(thinking_budget)
                    )
                )

            agent = Agent(
                name=name,
                model=resolved_model,
                instruction=item.get("instruction", "").strip(),
                description=item.get("role", f"Agent {name}"),
                tools=resolved_tools,
                generate_content_config=gen_config,
                disallow_transfer_to_parent=item.get("disallow_transfer_to_parent", False),
                disallow_transfer_to_peers=item.get("disallow_transfer_to_peers", False),
                before_model_callback=before_model_guard,
                on_model_error_callback=on_model_error_guard,
            )
            self.agents[name] = agent

            if item.get("is_root", False):
                self.root_agent_name = name
                root_agent = agent

        # If coordinator has sub_agents, link non-root agents as sub_agents to coordinator
        if root_agent:
            other_agents = [a for name, a in self.agents.items() if name != self.root_agent_name]
            root_agent.sub_agents = other_agents
            # Post-hoc sub_agents assignment skips ADK's model_post_init parent
            # wiring; set it explicitly so transfer_to_parent back to the
            # coordinator is available to sub-agents.
            for sub in other_agents:
                sub.parent_agent = root_agent

        for team_item in data.get("teams", []):
            self.create_runtime_team(
                name=team_item["name"],
                pattern=team_item.get("pattern", "supervisor"),
                members=team_item.get("members", []),
                description=team_item.get("description", ""),
                instruction=team_item.get("instruction", ""),
                model=team_item.get("model"),
                max_iterations=team_item.get("max_iterations", 3),
                persist=False,
            )

        self.commands = {}
        for cmd_item in data.get("commands", []):
            cmd_name = str(cmd_item["name"]).lstrip("/")
            self.commands[cmd_name] = {
                "name": cmd_name,
                "description": cmd_item.get("description", ""),
                "prompt": cmd_item.get("prompt", ""),
                "agent": cmd_item.get("agent"),
            }

        return root_agent or next(iter(self.agents.values()))

    def get_command(self, name: str) -> dict[str, Any] | None:
        """Return a registered custom command by name (with or without leading '/')."""
        return self.commands.get(name.lstrip("/"))

    def list_commands(self) -> list[dict[str, Any]]:
        """Return all registered custom commands."""
        return list(self.commands.values())

    def expand_command(self, text: str) -> tuple[str, str | None]:
        """Expand a '/command [args]' string using registered custom commands.

        Returns (expanded_prompt, target_agent_or_team). If the input is not a
        known slash command, returns (text, None) unchanged.
        """
        stripped = text.strip()
        if not stripped.startswith("/"):
            return text, None

        parts = stripped[1:].split(maxsplit=1)
        if not parts:
            return text, None

        cmd_name = parts[0]
        args = parts[1].strip() if len(parts) > 1 else ""
        cmd = self.commands.get(cmd_name)
        if not cmd:
            return text, None

        template = cmd.get("prompt", "").strip()
        if "{args}" in template:
            expanded = template.replace("{args}", args).strip()
        elif args:
            expanded = f"{template}\n\n{args}".strip()
        else:
            expanded = template

        return expanded, cmd.get("agent")

    def _persist_agent_to_yaml(
        self,
        name: str,
        role: str,
        instruction: str,
        tool_names: list[str] | None = None,
        model: str | None = None,
        fallback_models: list[str] | None = None,
    ) -> None:
        """Persists a new agent definition into the YAML configuration file."""
        if not self.config_path or not Path(self.config_path).exists():
            return

        with open(self.config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        if "agents" not in data or not isinstance(data["agents"], list):
            data["agents"] = []

        # Avoid duplicate entries in YAML
        for existing in data["agents"]:
            if existing.get("name") == name:
                return

        new_entry = {
            "name": name,
            "role": role,
            "model": model or self.default_model,
            "instruction": instruction.strip(),
            "tools": tool_names or [],
            "disallow_transfer_to_parent": False,
        }
        if fallback_models:
            new_entry["fallback_models"] = fallback_models

        data["agents"].append(new_entry)

        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)

    def _update_agent_model_in_yaml(
        self,
        name: str,
        model: str,
        fallback_models: list[str] | None = None,
    ) -> None:
        """Updates an existing agent's model in the YAML configuration file."""
        if not self.config_path or not Path(self.config_path).exists():
            return

        with open(self.config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        if "agents" not in data or not isinstance(data["agents"], list):
            return

        for entry in data["agents"]:
            if entry.get("name") == name:
                entry["model"] = model
                if fallback_models is not None:
                    if fallback_models:
                        entry["fallback_models"] = fallback_models
                    elif "fallback_models" in entry:
                        del entry["fallback_models"]
                break

        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)

    def set_agent_model(
        self,
        name: str,
        model: str,
        fallback_models: list[str] | None = None,
        persist: bool = False,
    ) -> dict[str, Any]:
        """Dynamically switches an agent's LLM model at runtime.

        Args:
            name: Name of the registered agent.
            model: Primary Gemini model identifier (e.g. 'gemini-2.5-flash').
            fallback_models: Optional list of fallback models.
            persist: If True, writes the model change permanently to YAML config.
        """
        agent = self.get_agent(name)
        if not agent:
            raise ValueError(f"Agent '{name}' not found in swarm registry.")

        resolved_model = self._resolve_agent_model(model, fallback_models)
        agent.model = resolved_model

        if persist and self.config_path:
            self._update_agent_model_in_yaml(name, model, fallback_models)

        effective_fallbacks = []
        if isinstance(resolved_model, FallbackModel):
            effective_fallbacks = [
                m if isinstance(m, str) else m.model for m in resolved_model.models[1:]
            ]

        return {
            "status": "success",
            "agent": name,
            "model": model,
            "fallback_models": effective_fallbacks,
            "persisted": persist,
        }

    def spawn_runtime_agent(
        self,
        name: str,
        role: str,
        instruction: str,
        tool_names: list[str] | None = None,
        model: str | None = None,
        fallback_models: list[str] | None = None,
        persist: bool = True,
    ) -> Agent:
        """Dynamically creates and registers a new Agent at runtime.

        Args:
            name: Unique name of the agent.
            role: Brief role description.
            instruction: Detailed system instruction.
            tool_names: Tool names to bind from catalog.
            model: Optional model override.
            fallback_models: Optional fallback models.
            persist: Whether to permanently write this agent to swarm/config/swarm_config.yaml.
        """
        if name in self.agents:
            raise ValueError(f"Agent '{name}' is already registered in the swarm.")

        # Ensure the spawned agent is instructed to save its results as
        # artifacts (it always receives the artifact tools below). Skip if the
        # coordinator already included such an instruction to avoid duplication.
        final_instruction = instruction.strip()
        if "save_artifact" not in final_instruction:
            final_instruction = f"{final_instruction}\n\n{DEFAULT_ARTIFACT_INSTRUCTION}"

        final_tools = list(tool_names) if tool_names is not None else []
        for default_tool in DEFAULT_ARTIFACT_TOOLS:
            if default_tool in self.tool_catalog and default_tool not in final_tools:
                final_tools.append(default_tool)

        resolved_tools = []
        for t in final_tools:
            if t in self.tool_catalog:
                resolved_tools.append(self.tool_catalog[t])

        primary_model = model or self.default_model
        resolved_model = self._resolve_agent_model(primary_model, fallback_models)

        new_agent = Agent(
            name=name,
            model=resolved_model,
            instruction=final_instruction,
            description=role,
            tools=resolved_tools,
            before_model_callback=before_model_guard,
            on_model_error_callback=on_model_error_guard,
        )
        self.agents[name] = new_agent

        # Dynamically link to root coordinator's sub_agents if coordinator exists
        if self.root_agent_name and self.root_agent_name in self.agents:
            root_agent = self.agents[self.root_agent_name]
            if root_agent.sub_agents is None:
                root_agent.sub_agents = []
            if new_agent not in root_agent.sub_agents:
                root_agent.sub_agents.append(new_agent)
            new_agent.parent_agent = root_agent

        # Permanent persistence to YAML
        if persist:
            self._persist_agent_to_yaml(
                name=name,
                role=role,
                instruction=final_instruction,
                tool_names=final_tools,
                model=primary_model,
                fallback_models=fallback_models,
            )

        return new_agent

    def get_agent(self, name: str) -> Agent | None:
        """Retrieve an agent by name."""
        return self.agents.get(name)

    def list_agents(self) -> list[dict[str, Any]]:
        """List summary of all registered agents in the swarm."""
        roster = []
        for name, agent in self.agents.items():
            tool_names = []
            for t in agent.tools:
                if hasattr(t, "name") and t.name:
                    tool_names.append(t.name)
                elif hasattr(t, "__name__"):
                    tool_names.append(t.__name__)
                elif "SkillToolset" in type(t).__name__:
                    tool_names.append("skills")
                elif "McpToolset" in type(t).__name__ or "MCPToolset" in type(t).__name__:
                    found_name = None
                    for cat_name, cat_val in self.tool_catalog.items():
                        if cat_val is t:
                            found_name = cat_name
                            break
                    tool_names.append(found_name or "mcp_toolset")
                else:
                    tool_names.append(str(t))
            model_val = getattr(agent, "model", self.default_model)
            primary_model = model_val
            fallback_list: list[str] = []
            if isinstance(model_val, FallbackModel):
                primary_model = model_val.model
                fallback_list = [
                    m if isinstance(m, str) else m.model for m in model_val.models[1:]
                ]
            elif hasattr(model_val, "model"):
                primary_model = getattr(model_val, "model", str(model_val))

            roster.append({
                "name": name,
                "role": agent.description,
                "model": primary_model,
                "fallback_models": fallback_list,
                "tools": tool_names,
                "is_root": (name == self.root_agent_name),
            })
        return roster

    def create_runtime_team(
        self,
        name: str,
        pattern: str = "supervisor",
        members: list[str] | None = None,
        description: str = "",
        instruction: str = "",
        model: str | None = None,
        max_iterations: int = 3,
        persist: bool = True,
    ) -> BaseAgent:
        """Create an agent team at runtime using ADK supervisor or workflow agents."""
        if name in self.agents or name in self.teams:
            raise ValueError(f"Agent or team '{name}' already exists.")

        member_names = members or []
        if not member_names:
            raise ValueError("A team must have at least one member agent.")

        missing = [m for m in member_names if m not in self.agents]
        if missing:
            raise ValueError(f"Unknown member agent(s): {', '.join(missing)}")

        member_agents = [
            self.agents[m].model_copy(update={"parent_agent": None})
            for m in member_names
        ]
        desc = description or f"{pattern.capitalize()} team: {', '.join(member_names)}"

        if pattern == "supervisor":
            resolved_model = self._resolve_agent_model(model or self.default_model)
            team_instruction = (
                instruction.strip()
                or f"You are the supervisor of team '{name}'. Coordinate and delegate tasks to your sub-agents: {', '.join(member_names)}."
            )
            team: BaseAgent = Agent(
                name=name,
                model=resolved_model,
                description=desc,
                instruction=team_instruction,
                sub_agents=member_agents,
                before_model_callback=before_model_guard,
                on_model_error_callback=on_model_error_guard,
            )
        elif pattern == "sequential":
            team = SequentialAgent(
                name=name,
                description=desc,
                sub_agents=member_agents,
            )
        elif pattern == "parallel":
            team = ParallelAgent(
                name=name,
                description=desc,
                sub_agents=member_agents,
            )
        elif pattern == "loop":
            team = LoopAgent(
                name=name,
                description=desc,
                sub_agents=member_agents,
                max_iterations=max_iterations,
            )
        else:
            raise ValueError(
                f"Unsupported team pattern '{pattern}'. Choose from: supervisor, sequential, parallel, loop."
            )

        self.teams[name] = team
        self.team_metadata[name] = {
            "name": name,
            "pattern": pattern,
            "members": list(member_names),
            "description": desc,
        }

        if persist:
            self._persist_team_to_yaml(
                name=name,
                pattern=pattern,
                members=member_names,
                description=desc,
                instruction=instruction,
                model=model,
                max_iterations=max_iterations,
            )

        return team

    def _persist_team_to_yaml(
        self,
        name: str,
        pattern: str,
        members: list[str],
        description: str,
        instruction: str = "",
        model: str | None = None,
        max_iterations: int = 3,
    ) -> None:
        """Persists a new team definition into the YAML configuration file."""
        if not self.config_path or not Path(self.config_path).exists():
            return

        with open(self.config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        if "teams" not in data or not isinstance(data["teams"], list):
            data["teams"] = []

        for existing in data["teams"]:
            if existing.get("name") == name:
                return

        entry: dict[str, Any] = {
            "name": name,
            "pattern": pattern,
            "description": description,
            "members": list(members),
        }
        if instruction:
            entry["instruction"] = instruction
        if model:
            entry["model"] = model
        if pattern == "loop":
            entry["max_iterations"] = max_iterations

        data["teams"].append(entry)

        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, sort_keys=False, default_flow_style=False)

    def list_teams(self) -> list[dict[str, Any]]:
        """List summary of all registered agent teams in the swarm."""
        return list(self.team_metadata.values())
