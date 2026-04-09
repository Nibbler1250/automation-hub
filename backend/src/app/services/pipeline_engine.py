"""Pipeline execution engine — chains automations sequentially."""

import json
import logging
from datetime import datetime, timezone
from typing import Any

from app.db.database import get_connection
from app.services import pipeline_service

logger = logging.getLogger(__name__)


class PipelineEngine:
    """Executes pipeline steps sequentially, passing output to next step."""

    async def execute_pipeline(
        self, pipeline_id: int, trigger_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Execute pipeline steps sequentially, passing output to next step."""
        async with get_connection() as conn:
            pipeline = await pipeline_service.get_pipeline(conn, pipeline_id)
            if not pipeline or not pipeline.get("is_active"):
                return {"error": "Pipeline not found or inactive"}

            steps = await pipeline_service.get_pipeline_steps(conn, pipeline_id)
            if not steps:
                return {"error": "Pipeline has no steps"}

            # Record execution start
            execution = await pipeline_service.record_execution(
                conn,
                {
                    "pipeline_id": pipeline_id,
                    "started_at": datetime.now(timezone.utc),
                    "status": "running",
                    "trigger_data": json.dumps(trigger_data),
                },
            )

            context = dict(trigger_data)
            steps_completed = 0

            try:
                for step in sorted(steps, key=lambda s: s["step_order"]):
                    # Check condition
                    condition = step.get("condition")
                    if condition:
                        if isinstance(condition, str):
                            condition = json.loads(condition)
                        if not self._evaluate_condition(condition, context):
                            continue

                    # Map input
                    input_mapping = step.get("input_mapping")
                    if input_mapping:
                        if isinstance(input_mapping, str):
                            input_mapping = json.loads(input_mapping)
                        input_data = self._map_input(input_mapping, context)
                    else:
                        input_data = context

                    # Execute the automation step
                    # For now, store the input as the step result
                    # Real execution will call automation_engine.run_single()
                    result = {
                        "step": step["step_order"],
                        "input": input_data,
                        "status": "executed",
                    }

                    context = {
                        **context,
                        f"step_{step['step_order']}_output": result,
                    }
                    steps_completed += 1

                # Update execution as success
                await pipeline_service.record_execution(
                    conn,
                    {
                        "pipeline_id": pipeline_id,
                        "started_at": execution.get(
                            "started_at", datetime.now(timezone.utc)
                        ),
                        "finished_at": datetime.now(timezone.utc),
                        "status": "success",
                        "steps_completed": steps_completed,
                        "result": json.dumps(context),
                    },
                )

                return {
                    "status": "success",
                    "steps_completed": steps_completed,
                    "context": context,
                }

            except Exception as e:
                logger.error("Pipeline %d failed: %s", pipeline_id, e)
                return {
                    "status": "failed",
                    "error": str(e),
                    "steps_completed": steps_completed,
                }

    def _evaluate_condition(
        self, condition: dict, context: dict
    ) -> bool:
        """Simple condition evaluator. Checks if a key exists and matches a value."""
        field = condition.get("field")
        operator = condition.get("operator", "exists")
        value = condition.get("value")

        if not field:
            return True

        ctx_value = context.get(field)
        if operator == "exists":
            return ctx_value is not None
        if operator == "equals":
            return ctx_value == value
        if operator == "not_equals":
            return ctx_value != value
        if operator == "gt":
            return ctx_value is not None and float(ctx_value) > float(value)
        if operator == "lt":
            return ctx_value is not None and float(ctx_value) < float(value)
        return True

    def _map_input(self, mapping: dict, context: dict) -> dict:
        """Map context values to step input based on mapping rules."""
        result = {}
        for target_key, source_path in mapping.items():
            if isinstance(source_path, str) and source_path.startswith("$"):
                # Reference to context: $amount, $step_1_output.result
                parts = source_path[1:].split(".")
                val: Any = context
                for part in parts:
                    if isinstance(val, dict):
                        val = val.get(part)
                    else:
                        val = None
                        break
                result[target_key] = val
            else:
                result[target_key] = source_path  # Static value
        return result


_engine: PipelineEngine | None = None


def get_pipeline_engine() -> PipelineEngine:
    """Get or create the singleton pipeline engine."""
    global _engine
    if _engine is None:
        _engine = PipelineEngine()
    return _engine
