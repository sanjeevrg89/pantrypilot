"""Custom ADK BasePlugin for OpenTelemetry tracing, metrics, and structured logs."""

from __future__ import annotations

import logging
import time
from typing import Any

from google.adk.agents.base_agent import BaseAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.invocation_context import InvocationContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins import BasePlugin
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types
from opentelemetry import trace
from opentelemetry.trace import Span, Status, StatusCode

from pantrypilot.observability.telemetry import get_meter, get_tracer, metrics_registry

logger = logging.getLogger("pantrypilot.observability")


class PantryPilotObservabilityPlugin(BasePlugin):
    """App-wide ADK plugin emitting OpenTelemetry spans, metrics, and JSON logs.

    Tracks:
    - Invocation, agent, LLM, and tool latency (ms)
    - Input/output/total token counts from Gemini `usage_metadata`
    - Tool call counts, error counts, and HITL confirmation pauses
    - Structured logs correlated with `trace_id`, `invocation_id`, `session_id`
    """

    def __init__(self, name: str = "pantrypilot_observability") -> None:
        super().__init__(name=name)
        self._tracer = get_tracer("pantrypilot.plugin")
        meter = get_meter("pantrypilot.plugin")
        self._otel_tool_calls = meter.create_counter(
            "pantrypilot.tool.calls",
            description="Total ADK tool invocations.",
        )
        self._otel_tool_errors = meter.create_counter(
            "pantrypilot.tool.errors",
            description="Total ADK tool execution errors.",
        )
        self._otel_tokens = meter.create_counter(
            "pantrypilot.llm.tokens",
            description="Total LLM tokens consumed.",
        )
        self._otel_latency = meter.create_histogram(
            "pantrypilot.duration_ms",
            unit="ms",
            description="Execution latency across agent, model, and tool stages.",
        )
        self._starts: dict[str, float] = {}
        self._spans: dict[str, Span] = {}

    @staticmethod
    def _key(kind: str, invocation_id: str, label: str) -> str:
        return f"{kind}:{invocation_id}:{label}"

    def _start(self, key: str, span_name: str, attrs: dict[str, Any]) -> None:
        self._starts[key] = time.perf_counter()
        span = self._tracer.start_span(span_name, attributes=attrs)
        self._spans[key] = span

    def _finish(
        self,
        key: str,
        metric_name: str,
        *,
        error: Exception | None = None,
        extra_attrs: dict[str, Any] | None = None,
    ) -> float:
        started = self._starts.pop(key, None)
        duration_ms = (time.perf_counter() - started) * 1000.0 if started is not None else 0.0
        metrics_registry.observe_ms(metric_name, duration_ms)
        self._otel_latency.record(duration_ms, {"stage": metric_name})

        span = self._spans.pop(key, None)
        if span is not None:
            span.set_attribute("duration_ms", round(duration_ms, 3))
            if extra_attrs:
                for attr_key, attr_val in extra_attrs.items():
                    if attr_val is not None:
                        span.set_attribute(attr_key, attr_val)
            if error is not None:
                span.record_exception(error)
                span.set_status(Status(StatusCode.ERROR, str(error)))
            else:
                span.set_status(Status(StatusCode.OK))
            span.end()
        return round(duration_ms, 3)

    async def before_run_callback(
        self, *, invocation_context: InvocationContext
    ) -> types.Content | None:
        inv_id = invocation_context.invocation_id
        session_id = invocation_context.session.id
        user_id = invocation_context.user_id
        metrics_registry.inc("runs.started")
        self._start(
            self._key("run", inv_id, "root"),
            "pantrypilot.run",
            {
                "invocation.id": inv_id,
                "session.id": session_id,
                "user.id": user_id,
                "app.name": invocation_context.app_name,
            },
        )
        logger.info(
            "run_started",
            extra={"invocation_id": inv_id, "session_id": session_id, "user_id": user_id},
        )
        return None

    async def after_run_callback(self, *, invocation_context: InvocationContext) -> None:
        inv_id = invocation_context.invocation_id
        # Close any orphaned child spans (e.g. when before_model_callback short-circuits).
        for orphan_key in list(self._spans):
            if f":{inv_id}:" in orphan_key and orphan_key != self._key("run", inv_id, "root"):
                self._finish(
                    orphan_key,
                    "orphan.latency_ms",
                    extra_attrs={"span.closed_reason": "run_ended_before_callback"},
                )
        duration_ms = self._finish(self._key("run", inv_id, "root"), "run.latency_ms")
        metrics_registry.inc("runs.completed")
        logger.info(
            "run_completed",
            extra={
                "invocation_id": inv_id,
                "session_id": invocation_context.session.id,
                "duration_ms": duration_ms,
            },
        )

    async def before_agent_callback(
        self, *, agent: BaseAgent, callback_context: CallbackContext
    ) -> types.Content | None:
        inv_id = callback_context.invocation_id
        metrics_registry.inc(f"agent.{agent.name}.calls")
        self._start(
            self._key("agent", inv_id, agent.name),
            f"pantrypilot.agent.{agent.name}",
            {"agent.name": agent.name, "invocation.id": inv_id},
        )
        logger.info(
            "agent_started",
            extra={"agent_name": agent.name, "invocation_id": inv_id},
        )
        return None

    async def after_agent_callback(
        self, *, agent: BaseAgent, callback_context: CallbackContext
    ) -> types.Content | None:
        inv_id = callback_context.invocation_id
        duration_ms = self._finish(
            self._key("agent", inv_id, agent.name),
            f"agent.{agent.name}.latency_ms",
        )
        logger.info(
            "agent_completed",
            extra={
                "agent_name": agent.name,
                "invocation_id": inv_id,
                "duration_ms": duration_ms,
            },
        )
        return None

    async def before_model_callback(
        self, *, callback_context: CallbackContext, llm_request: LlmRequest
    ) -> LlmResponse | None:
        inv_id = callback_context.invocation_id
        agent_name = callback_context.agent_name
        model_name = llm_request.model or "unknown"
        metrics_registry.inc("llm.calls")
        self._start(
            self._key("model", inv_id, agent_name),
            f"pantrypilot.llm.{agent_name}",
            {"agent.name": agent_name, "gen_ai.request.model": model_name},
        )
        return None

    async def after_model_callback(
        self, *, callback_context: CallbackContext, llm_response: LlmResponse
    ) -> LlmResponse | None:
        inv_id = callback_context.invocation_id
        agent_name = callback_context.agent_name
        usage = llm_response.usage_metadata
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0) if usage else 0
        output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0) if usage else 0
        total_tokens = int(
            getattr(usage, "total_token_count", 0) or (prompt_tokens + output_tokens)
        )

        if prompt_tokens:
            metrics_registry.inc("llm.tokens.prompt", prompt_tokens)
            self._otel_tokens.add(prompt_tokens, {"direction": "input", "agent": agent_name})
        if output_tokens:
            metrics_registry.inc("llm.tokens.output", output_tokens)
            self._otel_tokens.add(output_tokens, {"direction": "output", "agent": agent_name})
        if total_tokens:
            metrics_registry.inc("llm.tokens.total", total_tokens)

        duration_ms = self._finish(
            self._key("model", inv_id, agent_name),
            "llm.latency_ms",
            extra_attrs={
                "gen_ai.usage.input_tokens": prompt_tokens,
                "gen_ai.usage.output_tokens": output_tokens,
                "gen_ai.usage.total_tokens": total_tokens,
            },
        )
        span_ctx = trace.get_current_span().get_span_context()
        logger.info(
            "llm_completed",
            extra={
                "agent_name": agent_name,
                "invocation_id": inv_id,
                "prompt_tokens": prompt_tokens,
                "output_tokens": output_tokens,
                "duration_ms": duration_ms,
                "trace_valid": span_ctx.is_valid,
            },
        )
        return None

    async def on_model_error_callback(
        self,
        *,
        callback_context: CallbackContext,
        llm_request: LlmRequest,
        error: Exception,
    ) -> LlmResponse | None:
        inv_id = callback_context.invocation_id
        agent_name = callback_context.agent_name
        metrics_registry.inc("llm.errors")
        self._finish(
            self._key("model", inv_id, agent_name),
            "llm.latency_ms",
            error=error,
        )
        logger.warning(
            "llm_error",
            extra={
                "agent_name": agent_name,
                "invocation_id": inv_id,
                "error_type": type(error).__name__,
                "error": str(error),
            },
        )
        return None

    @staticmethod
    def _tool_label(tool: BaseTool, tool_context: ToolContext) -> str:
        call_id = getattr(tool_context, "function_call_id", None)
        return f"{tool.name}:{call_id}" if call_id else tool.name

    async def before_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
    ) -> dict[str, Any] | None:
        inv_id = tool_context.invocation_id
        metrics_registry.inc("tool.calls")
        metrics_registry.inc(f"tool.{tool.name}.calls")
        self._otel_tool_calls.add(1, {"tool": tool.name})
        self._start(
            self._key("tool", inv_id, self._tool_label(tool, tool_context)),
            f"pantrypilot.tool.{tool.name}",
            {
                "tool.name": tool.name,
                "tool.arg_keys": ",".join(sorted(tool_args.keys())),
                "invocation.id": inv_id,
            },
        )
        return None

    async def after_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        inv_id = tool_context.invocation_id
        status = result.get("status", "unknown") if isinstance(result, dict) else "unknown"
        if status == "pending_confirmation":
            metrics_registry.inc("hitl.confirmations.requested")
        elif status == "error":
            metrics_registry.inc("tool.errors.logical")
        duration_ms = self._finish(
            self._key("tool", inv_id, self._tool_label(tool, tool_context)),
            f"tool.{tool.name}.latency_ms",
            extra_attrs={"tool.status": str(status)},
        )
        logger.info(
            "tool_completed",
            extra={
                "tool_name": tool.name,
                "status": status,
                "invocation_id": inv_id,
                "duration_ms": duration_ms,
            },
        )
        return None

    async def on_tool_error_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        error: Exception,
    ) -> dict[str, Any] | None:
        inv_id = tool_context.invocation_id
        metrics_registry.inc("tool.errors.exceptions")
        self._otel_tool_errors.add(1, {"tool": tool.name, "error_type": type(error).__name__})
        self._finish(
            self._key("tool", inv_id, self._tool_label(tool, tool_context)),
            f"tool.{tool.name}.latency_ms",
            error=error,
        )
        logger.warning(
            "tool_error",
            extra={
                "tool_name": tool.name,
                "error_type": type(error).__name__,
                "error": str(error),
                "invocation_id": inv_id,
            },
        )
        return None
