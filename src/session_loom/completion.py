"""Zero-dependency shell tab-completion generator for bash, zsh, and fish."""

from __future__ import annotations

from .parsers import SUPPORTED_AGENTS

SUBCOMMANDS: tuple[str, ...] = (
    "init",
    "sync",
    "list",
    "search",
    "grep",
    "rg",
    "show",
    "handoff",
    "export",
    "diff",
    "watch",
    "stats",
    "projects",
    "whatif",
    "report",
    "log",
    "top",
    "diagnose",
    "blame",
    "distill",
    "prompts",
    "commands",
    "cmd",
    "history",
    "tools",
    "pr-notes",
    "why",
    "digest",
    "standup",
    "resume",
    "teleport",
    "card",
    "archive",
    "guard",
    "audit",
    "hook",
    "doctor",
    "setup-mcp",
    "pin",
    "unpin",
    "tag",
    "ui",
    "mcp",
    "completion",
)


def generate_completion(shell: str) -> str:
    """Return a ready-to-eval shell completion script for bash, zsh, or fish."""
    cmds = " ".join(SUBCOMMANDS)
    agents = " ".join(SUPPORTED_AGENTS)

    if shell == "bash":
        return f"""# bash completion for session-loom (eval "$(session-loom completion bash)")
_session_loom_completions() {{
  local cur prev words cword
  cur="${{COMP_WORDS[COMP_CWORD]}}"
  prev="${{COMP_WORDS[COMP_CWORD-1]}}"
  if [[ "$prev" == "--agent" || "$prev" == "--into" ]]; then
    COMPREPLY=( $(compgen -W "{agents}" -- "$cur") )
    return 0
  fi
  if [[ "$COMP_CWORD" -eq 1 ]]; then
    COMPREPLY=( $(compgen -W "{cmds}" -- "$cur") )
    return 0
  fi
}}
complete -F _session_loom_completions session-loom sloom
"""

    if shell == "zsh":
        cmd_entries = "\n".join(f"    '{c}'" for c in SUBCOMMANDS)
        return f"""#compdef session-loom sloom
# zsh completion for session-loom (eval "$(session-loom completion zsh)")
_session_loom() {{
  local -a subcommands agents
  subcommands=(
{cmd_entries}
  )
  agents=({agents})
  if [[ "$words[CURRENT-1]" == "--agent" || "$words[CURRENT-1]" == "--into" ]]; then
    _describe 'coding agent' agents
    return
  fi
  if (( CURRENT == 2 )); then
    _describe 'session-loom command' subcommands
    return
  fi
  _files
}}
compdef _session_loom session-loom sloom
"""

    if shell == "fish":
        lines = [
            "# fish completion for session-loom (session-loom completion fish | source)",
            "complete -c session-loom -f",
            "complete -c sloom -f",
        ]
        for c in SUBCOMMANDS:
            lines.append(f"complete -c session-loom -n '__fish_use_subcommand' -a '{c}'")
            lines.append(f"complete -c sloom -n '__fish_use_subcommand' -a '{c}'")
        lines.append(f"complete -c session-loom -l agent -xa '{agents}'")
        lines.append(f"complete -c sloom -l agent -xa '{agents}'")
        return "\n".join(lines) + "\n"

    raise ValueError(f"Unsupported shell: {shell}")
