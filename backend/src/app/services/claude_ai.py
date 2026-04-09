"""Claude AI integration service for running prompts and skills."""

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

import anthropic

logger = logging.getLogger(__name__)


class ClaudeAIService:
    """Service for interacting with the Anthropic Claude API."""

    def __init__(self) -> None:
        self.client = anthropic.AsyncAnthropic()

    async def run_prompt(self, ai_config: dict[str, Any], context: str) -> dict[str, Any]:
        """Run a prompt against Claude and return the result.

        Args:
            ai_config: Configuration dict with keys:
                - model: Model name (default: claude-haiku-4-5-20251001)
                - system_prompt: Optional system prompt
                - prompt: User prompt text
                - output_format: "json" or "text"
                - max_tokens: Max response tokens (default: 1024)
                - temperature: Sampling temperature (default: 0.0)
                - api_key: Optional API key (overrides env var)
            context: Additional context appended to the prompt.

        Returns:
            Dict with 'data' (parsed JSON or text) and 'tokens_used'.
        """
        model = ai_config.get("model", "claude-haiku-4-5-20251001")
        system_prompt = ai_config.get("system_prompt", "")
        user_prompt = ai_config.get("prompt", "")
        if context:
            user_prompt = f"{user_prompt}\n\n---\n{context}"

        # Use per-automation API key if provided, else default client
        api_key = ai_config.get("api_key")
        client = (
            anthropic.AsyncAnthropic(api_key=api_key)
            if api_key
            else self.client
        )

        try:
            response = await client.messages.create(
                model=model,
                max_tokens=ai_config.get("max_tokens", 1024),
                temperature=ai_config.get("temperature", 0.0),
                system=system_prompt if system_prompt else anthropic.NOT_GIVEN,
                messages=[{"role": "user", "content": user_prompt}],
            )
        except anthropic.APIError as e:
            logger.error("Claude API error: %s", e)
            return {"data": None, "error": str(e), "tokens_used": 0}

        result_text = response.content[0].text
        tokens_used = response.usage.input_tokens + response.usage.output_tokens

        if ai_config.get("output_format") == "json":
            try:
                return {"data": json.loads(result_text), "tokens_used": tokens_used}
            except json.JSONDecodeError:
                logger.warning("Claude response was not valid JSON, returning raw text")
                return {"data": result_text, "tokens_used": tokens_used}

        return {"data": result_text, "tokens_used": tokens_used}

    async def run_skill(self, skill: dict[str, Any], context: str) -> dict[str, Any]:
        """Run an AI skill (reusable prompt template) with the given context.

        Supports advanced features:
        - Preprocessing: transform context before sending to Claude
        - Few-shot examples: inject example pairs for better results
        - Output schema: instruct Claude to follow a JSON schema
        - Postprocessing: transform Claude's response

        Args:
            skill: Skill record from the ai_skills table.
            context: Content to substitute into the prompt template.

        Returns:
            Dict with 'data' and 'tokens_used'.
        """
        # --- Parse JSON config fields ---
        preprocessing = self._parse_json_field(skill.get("preprocessing"))
        postprocessing = self._parse_json_field(skill.get("postprocessing"))
        few_shot_examples = self._parse_json_field(skill.get("few_shot_examples"))
        output_schema = self._parse_json_field(skill.get("output_schema"))

        # --- Step 1: Preprocessing ---
        context = self._apply_preprocessing(context, preprocessing)

        # --- Step 2: Build prompt with output schema instruction ---
        user_prompt = skill["user_prompt_template"].replace("{content}", context)
        if output_schema:
            schema_str = json.dumps(output_schema, indent=2)
            user_prompt += (
                f"\n\nYou MUST respond with valid JSON matching this schema:\n"
                f"```json\n{schema_str}\n```\n"
                f"Return ONLY the JSON object, no extra text."
            )

        # --- Step 3: Build messages with few-shot examples ---
        messages: list[dict[str, str]] = []
        if few_shot_examples and isinstance(few_shot_examples, list):
            for example in few_shot_examples:
                if isinstance(example, dict) and "input" in example and "output" in example:
                    messages.append({"role": "user", "content": str(example["input"])})
                    messages.append({"role": "assistant", "content": str(example["output"])})
        messages.append({"role": "user", "content": user_prompt})

        # --- Step 4: Call Claude ---
        model = skill.get("model", "claude-haiku-4-5-20251001")
        system_prompt = skill.get("system_prompt", "")

        api_key = skill.get("api_key")
        client = (
            anthropic.AsyncAnthropic(api_key=api_key)
            if api_key
            else self.client
        )

        try:
            response = await client.messages.create(
                model=model,
                max_tokens=skill.get("max_tokens", 1024),
                temperature=float(skill.get("temperature", "0.0")),
                system=system_prompt if system_prompt else anthropic.NOT_GIVEN,
                messages=messages,
            )
        except anthropic.APIError as e:
            logger.error("Claude API error in run_skill: %s", e)
            return {"data": None, "error": str(e), "tokens_used": 0}

        result_text = response.content[0].text
        tokens_used = response.usage.input_tokens + response.usage.output_tokens

        # --- Step 5: Base output parsing ---
        output_format = skill.get("output_format", "text")
        if output_format == "json" or output_schema:
            try:
                data: Any = json.loads(result_text)
            except json.JSONDecodeError:
                # Try extracting JSON from markdown code block
                match = re.search(r"```(?:json)?\s*(.*?)\s*```", result_text, re.DOTALL)
                if match:
                    try:
                        data = json.loads(match.group(1))
                    except json.JSONDecodeError:
                        data = result_text
                else:
                    data = result_text
        else:
            data = result_text

        # --- Step 6: Postprocessing ---
        data = self._apply_postprocessing(data, postprocessing, output_schema)

        return {"data": data, "tokens_used": tokens_used}

    # ------------------------------------------------------------------
    # Preprocessing / Postprocessing helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_json_field(value: Any) -> Any:
        """Parse a JSON string field, returning None on failure."""
        if value is None:
            return None
        if isinstance(value, (dict, list)):
            return value
        if isinstance(value, str):
            try:
                return json.loads(value)
            except (json.JSONDecodeError, ValueError):
                return None
        return None

    @staticmethod
    def _apply_preprocessing(context: str, config: dict[str, Any] | None) -> str:
        """Apply preprocessing rules to the context before sending to Claude."""
        if not config or not isinstance(config, dict):
            return context

        # inject_date: prepend current date
        if config.get("inject_date"):
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            context = f"Current date: {now}\n\n{context}"

        # truncate: limit character count
        max_chars = config.get("truncate")
        if max_chars and isinstance(max_chars, int) and len(context) > max_chars:
            context = context[:max_chars] + "\n...[truncated]"

        # extract_fields: keep only specific JSON fields
        extract_fields = config.get("extract_fields")
        if extract_fields and isinstance(extract_fields, list):
            try:
                parsed = json.loads(context)
                if isinstance(parsed, dict):
                    filtered = {k: v for k, v in parsed.items() if k in extract_fields}
                    context = json.dumps(filtered, indent=2, default=str)
                elif isinstance(parsed, list):
                    filtered_list = [
                        {k: v for k, v in item.items() if k in extract_fields}
                        for item in parsed
                        if isinstance(item, dict)
                    ]
                    context = json.dumps(filtered_list, indent=2, default=str)
            except (json.JSONDecodeError, ValueError):
                pass  # keep original context

        # format: reformat the context
        fmt = config.get("format")
        if fmt == "json_pretty":
            try:
                parsed = json.loads(context)
                context = json.dumps(parsed, indent=2, default=str)
            except (json.JSONDecodeError, ValueError):
                pass
        elif fmt == "csv":
            try:
                parsed = json.loads(context)
                if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                    headers = list(parsed[0].keys())
                    lines = [",".join(headers)]
                    for row in parsed:
                        lines.append(",".join(str(row.get(h, "")) for h in headers))
                    context = "\n".join(lines)
            except (json.JSONDecodeError, ValueError):
                pass

        return context

    @staticmethod
    def _apply_postprocessing(
        data: Any,
        config: dict[str, Any] | None,
        output_schema: dict[str, Any] | None,
    ) -> Any:
        """Apply postprocessing rules to Claude's response."""
        if not config or not isinstance(config, dict):
            return data

        # extract_json: attempt to parse text as JSON
        if config.get("extract_json") and isinstance(data, str):
            try:
                data = json.loads(data)
            except (json.JSONDecodeError, ValueError):
                # Try extracting from markdown
                match = re.search(r"```(?:json)?\s*(.*?)\s*```", data, re.DOTALL)
                if match:
                    try:
                        data = json.loads(match.group(1))
                    except (json.JSONDecodeError, ValueError):
                        pass

        # extract_field: get a specific field from JSON response
        field = config.get("extract_field")
        if field and isinstance(data, dict):
            data = data.get(field, data)

        # strip_markdown: remove markdown formatting
        if config.get("strip_markdown") and isinstance(data, str):
            # Remove code blocks
            data = re.sub(r"```[\s\S]*?```", "", data)
            # Remove headers
            data = re.sub(r"^#{1,6}\s+", "", data, flags=re.MULTILINE)
            # Remove bold/italic
            data = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", data)
            # Remove links, keep text
            data = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", data)
            data = data.strip()

        # validate_schema: log warning if response doesn't match schema
        if config.get("validate_schema") and output_schema and isinstance(data, dict):
            required = output_schema.get("required", [])
            missing = [k for k in required if k not in data]
            if missing:
                logger.warning(
                    "Schema validation: missing required fields %s", missing
                )

        return data

    async def run_document_prompt(
        self,
        document_base64: str,
        media_type: str,
        system_prompt: str,
        user_prompt: str,
        model: str = "claude-sonnet-4-6-20250514",
        max_tokens: int = 4096,
    ) -> dict[str, Any]:
        """Analyse un document (PDF) avec Claude Vision.

        Args:
            document_base64: Document encodé en base64.
            media_type: Type MIME (application/pdf).
            system_prompt: Instructions système.
            user_prompt: Question/instruction utilisateur.
            model: Modèle Claude à utiliser.
            max_tokens: Tokens max en sortie.

        Returns:
            Dict avec 'data' (JSON parsé) et 'tokens_used'.
        """
        try:
            response = await self.client.messages.create(
                model=model,
                max_tokens=max_tokens,
                temperature=0.0,
                system=system_prompt,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "document",
                                "source": {
                                    "type": "base64",
                                    "media_type": media_type,
                                    "data": document_base64,
                                },
                            },
                            {
                                "type": "text",
                                "text": user_prompt,
                            },
                        ],
                    }
                ],
            )
        except anthropic.APIError as e:
            logger.error("Claude Vision API error: %s", e)
            return {
                "data": None,
                "error": str(e),
                "tokens_used": 0,
            }

        result_text = response.content[0].text
        tokens_used = (
            response.usage.input_tokens
            + response.usage.output_tokens
        )

        try:
            # Extraire le JSON de la réponse
            data = json.loads(result_text)
            return {"data": data, "tokens_used": tokens_used}
        except json.JSONDecodeError:
            # Tenter d'extraire le JSON d'un bloc ```json
            import re
            match = re.search(
                r"```json\s*(.*?)\s*```",
                result_text,
                re.DOTALL,
            )
            if match:
                try:
                    data = json.loads(match.group(1))
                    return {
                        "data": data,
                        "tokens_used": tokens_used,
                    }
                except json.JSONDecodeError:
                    pass
            return {
                "data": result_text,
                "tokens_used": tokens_used,
            }


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_ai_service: ClaudeAIService | None = None


def get_claude_ai_service() -> ClaudeAIService:
    """Get or create the singleton ClaudeAIService instance."""
    global _ai_service
    if _ai_service is None:
        _ai_service = ClaudeAIService()
    return _ai_service
