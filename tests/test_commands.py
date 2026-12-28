from pathlib import Path

from swarm.registry import SwarmRegistry


def test_load_and_expand_commands(tmp_path: Path) -> None:
    cfg = tmp_path / "swarm_config.yaml"
    cfg.write_text(
        """
version: "1.0"
swarm:
  name: test_swarm
  default_model: gemini-3.5-flash
agents:
  - name: coordinator
    role: Root
    is_root: true
    instruction: Root agent
commands:
  - name: review
    description: Code review shortcut
    agent: code_reviewer
    prompt: |
      Review this target:
      {args}
  - name: /brief
    description: Quick summary
    prompt: Summarize concisely.
""",
        encoding="utf-8",
    )

    registry = SwarmRegistry()
    registry.load_from_config(str(cfg))

    assert len(registry.list_commands()) == 2
    assert registry.get_command("review") is not None
    assert registry.get_command("/brief") is not None

    prompt, agent = registry.expand_command("/review src/main.py")
    assert prompt == "Review this target:\nsrc/main.py"
    assert agent == "code_reviewer"

    prompt_no_placeholder, agent_none = registry.expand_command("/brief extra context")
    assert prompt_no_placeholder == "Summarize concisely.\n\nextra context"
    assert agent_none is None

    unchanged, target = registry.expand_command("/unknown arg")
    assert unchanged == "/unknown arg"
    assert target is None

    plain, target_plain = registry.expand_command("hello world")
    assert plain == "hello world"
    assert target_plain is None
