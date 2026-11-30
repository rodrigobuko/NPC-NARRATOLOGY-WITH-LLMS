"""LangChain chat model backed by the local `opencode run` CLI.

No API key. Uses OpenCode's own provider/auth and its free `opencode/...-free`
models. It invokes `opencode run --format json` and extracts `type=text`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any

from langchain_core.language_models.chat_models import SimpleChatModel
from langchain_core.messages import BaseMessage

from .llm import content_to_text  # type: ignore[cycle]


def _message_to_text(message: BaseMessage) -> str:
    role = message.type
    content = content_to_text(message.content)
    return f"{role}: {content}"


def parse_opencode_jsonl(stdout: str) -> str:
    """Extract text from `opencode run --format json` event lines."""

    texts: list[str] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "text":
            part = event.get("part", {})
            if isinstance(part, dict) and part.get("text") is not None:
                texts.append(str(part["text"]))
        elif event.get("type") == "error":
            err = event.get("error") or event.get("part") or event
            raise RuntimeError(f"opencode error: {err}")
    return "".join(texts).strip()


class OpenCodeCLIChatModel(SimpleChatModel):
    model_name: str = "opencode/seaglass-alpha-free"
    executable: str = "opencode"
    timeout: int = 60
    cwd: str | None = None
    standalone: bool = False

    @property
    def _llm_type(self) -> str:
        return "opencode-cli"

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {"model_name": self.model_name, "executable": self.executable}

    def _call(self, messages: list[BaseMessage], stop: list[str] | None = None, run_manager: Any | None = None, **kwargs: Any) -> str:
        exe = shutil.which(self.executable) or self.executable
        prompt = "\n".join(_message_to_text(m) for m in messages)
        # Keep it a pure chat model; do not let OpenCode edit project files.
        prompt += "\n\nReturn only the requested answer. Do not use tools. Do not modify files."
        cmd = [exe, "run", "--model", self.model_name, "--format", "json"]
        if self.standalone:
            cmd.append("--standalone")
        cmd.append(prompt)
        proc = subprocess.run(
            cmd,
            input="",
            capture_output=True,
            text=True,
            timeout=self.timeout,
            cwd=self.cwd or os.getcwd(),
            shell=False,
            check=False,
        )
        text = parse_opencode_jsonl(proc.stdout)
        if not text:
            err = proc.stderr.strip() or proc.stdout.strip()
            if proc.returncode != 0:
                raise RuntimeError(f"opencode run failed ({proc.returncode}): {err[:1000]}")
            return proc.stdout.strip()
        if proc.returncode != 0:
            raise RuntimeError(f"opencode run failed ({proc.returncode}): {(proc.stderr or '').strip()[:1000]}")
        return text
