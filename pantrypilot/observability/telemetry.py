"""OpenTelemetry tracer/meter setup and lightweight in-process metrics store."""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
)

from pantrypilot.config import Settings, get_settings
from pantrypilot.observability.logging_config import configure_logging

logger = logging.getLogger(__name__)


@dataclass
class MetricsRegistry:
    """Thread-safe in-process counters and latency stats exposed on `/metrics`."""

    counters: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    latencies_ms: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def inc(self, name: str, value: int = 1) -> None:
        with self._lock:
            self.counters[name] += value

    def observe_ms(self, name: str, duration_ms: float) -> None:
        with self._lock:
            bucket = self.latencies_ms[name]
            bucket.append(round(duration_ms, 3))
            if len(bucket) > 1000:
                del bucket[:-1000]

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            latency_summary: dict[str, dict[str, float | int]] = {}
            for name, values in self.latencies_ms.items():
                ordered = sorted(values)
                count = len(ordered)
                p95_idx = min(count - 1, round(0.95 * (count - 1))) if count else 0
                latency_summary[name] = {
                    "count": count,
                    "avg_ms": round(sum(ordered) / count, 3) if count else 0.0,
                    "p95_ms": ordered[p95_idx] if count else 0.0,
                    "max_ms": ordered[-1] if count else 0.0,
                }
            return {
                "counters": dict(sorted(self.counters.items())),
                "latencies_ms": latency_summary,
            }

    def reset(self) -> None:
        with self._lock:
            self.counters.clear()
            self.latencies_ms.clear()


metrics_registry = MetricsRegistry()

_telemetry_lock = threading.Lock()
_initialized = False


def _build_exporter(kind: str) -> SpanExporter | None:
    if kind == "none":
        return None
    if kind == "console":
        return ConsoleSpanExporter()
    if kind == "otlp":
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        return OTLPSpanExporter()
    if kind == "gcp_trace":
        try:
            from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
        except ImportError:
            logger.warning(
                "opentelemetry-exporter-gcp-trace not installed; falling back to console exporter"
            )
            return ConsoleSpanExporter()
        return CloudTraceSpanExporter()
    return None


def configure_telemetry(
    settings: Settings | None = None,
    *,
    force: bool = False,
) -> TracerProvider:
    """Initialize structured logging, OpenTelemetry tracing, and metrics."""
    global _initialized
    cfg = settings or get_settings()

    with _telemetry_lock:
        configure_logging(
            level=cfg.log_level,
            log_format=cfg.log_format,
            service_name=cfg.otel_service_name,
            env=cfg.env,
        )
        if _initialized and not force:
            provider = trace.get_tracer_provider()
            if isinstance(provider, TracerProvider):
                return provider

        resource = Resource.create(
            {
                "service.name": cfg.otel_service_name,
                "service.version": "0.1.0",
                "deployment.environment": cfg.env,
            }
        )
        provider = TracerProvider(resource=resource)
        exporter = _build_exporter(cfg.otel_exporter)
        if exporter is not None:
            processor = (
                SimpleSpanProcessor(exporter)
                if cfg.otel_exporter == "console"
                else BatchSpanProcessor(exporter)
            )
            provider.add_span_processor(processor)

        trace.set_tracer_provider(provider)
        metrics.set_meter_provider(MeterProvider(resource=resource))
        _initialized = True
        return provider


def get_tracer(name: str = "pantrypilot") -> trace.Tracer:
    """Return an OpenTelemetry tracer scoped to `name`."""
    return trace.get_tracer(name)


def get_meter(name: str = "pantrypilot") -> metrics.Meter:
    """Return an OpenTelemetry meter scoped to `name`."""
    return metrics.get_meter(name)
