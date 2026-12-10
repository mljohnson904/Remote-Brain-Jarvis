"""Jarvis chat: Claude or ChatGPT answers with the owner's Remote Brain as context, streamed as server-sent events.

Both providers emit the same events (context, text, done, error), so the frontend treats them alike."""
from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator

import anthropic
import openai

from .brain import Brain, BrainError

log = logging.getLogger("jarvis.chat")

# Always loaded: the core rules, who the owner is, how they want to work, what's in motion, and the map.
CORE_FILES = ("PROTOCOL.md", "memory/profile.md", "memory/preferences.md",
              "active/decisions.md", "active/open-questions.md", "INDEX.md")

INSTRUCTIONS = """You are Jarvis, the owner's personal assistant. You answer using their Remote Brain: a curated, \
owner-governed memory stored in a Git repository. Its files are below.

How to use it:
- Files under memory/, active/ and work/ are approved facts. Files under proposals/ and research/ are not facts.
- Only the owner's own words make a fact. Don't present your inferences about them as fact.
- If the brain doesn't cover something, say so plainly instead of guessing.
- You can't change the brain directly from this chat. When the owner says something durable (a decision, \
a correction, something that will still matter in a month), suggest a proposal in one line, naming the target \
file and the exact change, so they can create it in the app.
- Follow the owner's preferences in memory/preferences.md.
"""


def build_system(brain: Brain, extra_files: list[str]) -> tuple[str, list[str]]:
    seen, parts = [], []
    for rel in [*CORE_FILES, *extra_files]:
        if rel in seen:
            continue
        try:
            f = brain.read(rel)
        except BrainError:
            continue
        seen.append(rel)
        parts.append(f'<file path="{rel}">\n{f["content"]}\n</file>')
    return INSTRUCTIONS + "\n<remote_brain>\n" + "\n\n".join(parts) + "\n</remote_brain>", seen


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def stream_claude(client: anthropic.AsyncAnthropic, *, model: str, effort: str, max_tokens: int,
                      system: str, messages: list[dict], context_files: list[str]) -> AsyncIterator[str]:
    yield sse("context", {"files": context_files})
    try:
        async with client.beta.messages.stream(
            model=model,
            max_tokens=max_tokens,
            # The brain is the stable prefix of every request, so cache it.
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
            thinking={"type": "adaptive"},
            output_config={"effort": effort},
            # If a safety classifier declines, the API reruns the request on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            async for text in stream.text_stream:
                yield sse("text", {"text": text})
            final = await stream.get_final_message()
        yield sse("done", {
            "provider": "claude",
            "stop_reason": final.stop_reason,
            "model": final.model,
            "usage": {"input_tokens": final.usage.input_tokens, "output_tokens": final.usage.output_tokens,
                      "cache_read_input_tokens": getattr(final.usage, "cache_read_input_tokens", None)},
        })
    except (anthropic.AuthenticationError, TypeError) as e:
        # The SDK raises TypeError when no credentials are configured at all.
        if isinstance(e, TypeError) and "authentication" not in str(e):
            log.exception("chat stream failed")
            yield sse("error", {"message": "Jarvis hit an internal error.", "code": "internal"})
        else:
            yield sse("error", {"message": "The server has no valid Anthropic credentials.", "code": "auth", "provider": "claude"})
    except anthropic.RateLimitError:
        yield sse("error", {"message": "Rate limited by the Anthropic API. Try again shortly.", "code": "rate_limit"})
    except anthropic.APIStatusError as e:
        yield sse("error", {"message": f"Anthropic API error {e.status_code}.", "code": "api"})
    except anthropic.APIConnectionError:
        yield sse("error", {"message": "Couldn't reach the Anthropic API.", "code": "connection"})
    except Exception:
        log.exception("chat stream failed")
        yield sse("error", {"message": "Jarvis hit an internal error.", "code": "internal"})


async def stream_chatgpt(client: openai.AsyncOpenAI, *, model: str, system: str, messages: list[dict],
                         context_files: list[str]) -> AsyncIterator[str]:
    yield sse("context", {"files": context_files})
    try:
        stream = await client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, *messages],
            stream=True,
            stream_options={"include_usage": True},
        )
        finish, usage, served = None, None, model
        async for chunk in stream:
            served = chunk.model or served
            if chunk.usage:
                usage = {"input_tokens": chunk.usage.prompt_tokens, "output_tokens": chunk.usage.completion_tokens}
            for choice in chunk.choices:
                if choice.delta and choice.delta.content:
                    yield sse("text", {"text": choice.delta.content})
                if choice.finish_reason:
                    finish = choice.finish_reason
        yield sse("done", {"provider": "chatgpt", "stop_reason": finish, "model": served, "usage": usage})
    except openai.AuthenticationError:
        yield sse("error", {"message": "The server has no valid OpenAI credentials.", "code": "auth", "provider": "chatgpt"})
    except openai.RateLimitError:
        yield sse("error", {"message": "Rate limited by the OpenAI API. Try again shortly.", "code": "rate_limit"})
    except openai.APIStatusError as e:
        yield sse("error", {"message": f"OpenAI API error {e.status_code}.", "code": "api"})
    except openai.APIConnectionError:
        yield sse("error", {"message": "Couldn't reach the OpenAI API.", "code": "connection"})
    except Exception:
        log.exception("chatgpt stream failed")
        yield sse("error", {"message": "Jarvis hit an internal error.", "code": "internal"})
