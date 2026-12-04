# How-To: Switch LLM Models at Runtime & Configure Automatic Fallback

This guide explains how to dynamically change agent LLM models at runtime and configure automated multi-tiered fallback to the default model when an API error, rate limit (HTTP 429), or service outage (HTTP 500/502/503/504) occurs.

---

## Overview: The 3-Tier Model Resilience Architecture

To prevent API outages or quota limits on high-tier models (such as `gemini-4-carbon` or `gemini-4-neon`) from crashing multi-agent coordination, ADK Agent Swarm provides three layers of resilience:

1. **Tier 1 (In-Flight Transparent Failover)**: Uses Google ADK's native `FallbackModel` inside the model invocation loop. Retriable errors immediately trigger request rollback and seamless failover to the next model in the chain within the exact same turn.
2. **Tier 2 (Delegation Runtime Error Recovery)**: If an unhandled model exception escapes during `delegate_to_agent`, the orchestrator switches the agent's model to `default_model` (`gemini-3.8-flash`) and retries the task once before reporting an error.
3. **Tier 3 (Dynamic Runtime Model Switching)**: The coordinator agent and users can inspect and change any agent's LLM model on the fly using `set_agent_model`, with optional permanent configuration persistence.

---

## 1. Configuring Global & Per-Agent Fallbacks

In [swarm/config/swarm_config.yaml](../../swarm/config/swarm_config.yaml), define the default model and global fallback chain:

```yaml
version: '1.0'
swarm:
  name: adk_agent_swarm
  default_model: gemini-3.8-flash
  fallback_models:
    - gemini-3.8-flash
    - gemini-2.5-flash
  auto_fallback: true
```

### Global Auto-Fallback (`auto_fallback: true`)
When `auto_fallback: true` is enabled (the default), `SwarmRegistry` automatically attaches `default_model` as the backup model for any agent whose configured model differs from `default_model`.

For example, an agent configured with:
```yaml
agents:
  - name: code_reviewer
    model: gemini-4-carbon
```
is automatically instantiated as:
```python
FallbackModel(models=["gemini-4-carbon", "gemini-3.8-flash"])
```

### Explicit Per-Agent Fallbacks
You can also define custom fallback chains for specific specialists:

```yaml
agents:
  - name: security_auditor
    model: gemini-4-carbon
    fallback_models:
      - gemini-2.5-pro
      - gemini-3.8-flash
```

When `security_auditor` runs:
1. It attempts `gemini-4-carbon`.
2. If it encounters a 429 quota or 503 outage, it falls back to `gemini-2.5-pro`.
3. If that also fails, it falls back to `gemini-3.8-flash`.

---

## 2. Dynamically Switching Models at Runtime

You can switch any agent's LLM model during a running session without restarting the server.

### Option A: Via Coordinator in Chat
Ask the coordinator in the DevUI chat or CLI:

> *"Please switch the `code_reviewer` model to `gemini-2.5-flash` permanently."*

The coordinator calls the `set_agent_model` tool:

```python
set_agent_model(
    agent_name="code_reviewer",
    model="gemini-2.5-flash",
    persist=True
)
```

### Option B: Programmatically via `SwarmRegistry`
In Python code or custom workflows:

```python
# Transient model switch (active during current process lifetime)
registry.set_agent_model("code_reviewer", "gemini-2.5-flash")

# Permanent model switch (rewrites swarm/config/swarm_config.yaml)
registry.set_agent_model("code_reviewer", "gemini-2.5-flash", persist=True)
```

---

## 3. Inspecting Active Models & Fallback Chains

Use `list_swarm_agents` in chat or `registry.list_agents()` in Python:

```python
agents = registry.list_agents()
for a in agents:
    print(f"Agent: {a['name']}, Primary Model: {a['model']}, Fallbacks: {a['fallback_models']}")
```

Sample output:
```
Agent: coordinator, Primary Model: gemini-4-neon, Fallbacks: ['gemini-3.8-flash']
Agent: code_reviewer, Primary Model: gemini-4-carbon, Fallbacks: ['gemini-3.8-flash']
Agent: generalist, Primary Model: gemini-3.8-flash, Fallbacks: ['gemini-2.5-flash']
```

---

## 4. How Delegation Error Recovery Works

When `coordinator` invokes `delegate_to_agent(agent_name="researcher", task_prompt="...")`:

1. If the specialist's primary model execution throws an unexpected model failure or runs out of retries:
2. `delegate_to_agent` catches the exception.
3. If the agent's model is not already the swarm's `default_model`:
   - It automatically re-assigns `agent.model = registry.default_model`.
   - It re-executes the subtask once.
4. When recovered, the tool returns the output along with recovery metadata:
   ```json
   {
     "status": "success",
     "agent": "researcher",
     "output": "...",
     "model_fallback_recovered": true,
     "fallback_note": "Execution failed on primary model (...). Automatically fell back and recovered using default model 'gemini-3.8-flash'."
   }
   ```

---

## 5. Testing Model Fallback

Run the dedicated test suite:

```bash
uv run pytest tests/test_model_fallback.py -v
```

This verifies:
- Automatic `FallbackModel` resolution for non-default models.
- Explicit fallback chains in YAML.
- Runtime dynamic switching via `set_agent_model` (transient and persisted).
- In-flight 429 transparent failover.
- Delegation recovery retrying with `default_model`.
