"""Normalized data models shared across all coding-agent adapters."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class TokenUsage:
    """Normalized token accounting for a single turn or whole session."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_tokens
            + self.cache_write_tokens
        )

    @property
    def cache_hit_ratio(self) -> float:
        denom = self.input_tokens + self.cache_read_tokens + self.cache_write_tokens
        if denom <= 0:
            return 0.0
        return self.cache_read_tokens / denom

    def add(self, other: TokenUsage) -> None:
        self.input_tokens += max(0, other.input_tokens)
        self.output_tokens += max(0, other.output_tokens)
        self.cache_read_tokens += max(0, other.cache_read_tokens)
        self.cache_write_tokens += max(0, other.cache_write_tokens)
        self.reasoning_tokens += max(0, other.reasoning_tokens)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "cache_write_tokens": self.cache_write_tokens,
            "reasoning_tokens": self.reasoning_tokens,
            "total_tokens": self.total_tokens,
            "cache_hit_ratio": round(self.cache_hit_ratio, 4),
        }


@dataclass(slots=True)
class ToolCall:
    """A normalized tool invocation and optional paired result."""

    name: str
    call_id: str = ""
    arguments_preview: str = ""
    output_preview: str = ""
    is_error: bool = False
    file_path: str = ""
    command: str = ""
    kind: str = "other"  # read | write | shell | search | web | other

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Turn:
    """One normalized message/step inside a coding-agent session."""

    index: int
    role: str  # user | assistant | tool | system
    timestamp: str = ""
    text: str = ""
    thinking: str = ""
    model: str = ""
    usage: TokenUsage = field(default_factory=TokenUsage)
    tool_calls: list[ToolCall] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "role": self.role,
            "timestamp": self.timestamp,
            "text": self.text,
            "thinking": self.thinking,
            "model": self.model,
            "usage": self.usage.to_dict(),
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
        }


@dataclass(slots=True)
class Session:
    """A normalized coding-agent session from any supported local tool."""

    id: str
    agent: str  # claude | codex | antigravity | gemini | pi | hermes | opencode
    source_path: str
    title: str = ""
    project: str = ""
    cwd: str = ""
    git_branch: str = ""
    model: str = ""
    started_at: str = ""
    updated_at: str = ""
    file_mtime: float = 0.0
    file_size: int = 0
    turns: list[Turn] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)
    files_read: list[str] = field(default_factory=list)
    files_edited: list[str] = field(default_factory=list)
    commands_run: list[str] = field(default_factory=list)
    estimated_cost_usd: float = 0.0

    @property
    def turn_count(self) -> int:
        return len(self.turns)

    @property
    def tool_call_count(self) -> int:
        return sum(len(t.tool_calls) for t in self.turns)

    @property
    def error_count(self) -> int:
        return sum(1 for t in self.turns for tc in t.tool_calls if tc.is_error)

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "agent": self.agent,
            "title": self.title,
            "project": self.project,
            "cwd": self.cwd,
            "git_branch": self.git_branch,
            "model": self.model,
            "started_at": self.started_at,
            "updated_at": self.updated_at,
            "turn_count": self.turn_count,
            "tool_call_count": self.tool_call_count,
            "error_count": self.error_count,
            "usage": self.usage.to_dict(),
            "estimated_cost_usd": round(self.estimated_cost_usd, 4),
            "files_edited": self.files_edited[:20],
            "files_read": self.files_read[:20],
            "source_path": self.source_path,
        }

    def to_dict(self) -> dict[str, Any]:
        data = self.to_summary_dict()
        data["commands_run"] = self.commands_run[:40]
        data["turns"] = [t.to_dict() for t in self.turns]
        return data
