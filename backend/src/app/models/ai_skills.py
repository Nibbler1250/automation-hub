"""AI Skills model for reusable prompt templates."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Table, Text, text

from app.db.database import metadata

ai_skills = Table(
    "ai_skills",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("name", String(100), unique=True, nullable=False),
    Column("description", Text, nullable=True),
    Column("model", String(100), nullable=False, server_default=text("'claude-haiku-4-5-20251001'")),
    Column("system_prompt", Text, nullable=True),
    Column("user_prompt_template", Text, nullable=False),
    Column("output_format", String(20), nullable=False, server_default=text("'text'")),  # json, text, markdown
    Column("max_tokens", Integer, nullable=False, server_default=text("1024")),
    Column("temperature", String(10), nullable=False, server_default=text("'0.0'")),
    Column("example_input", Text, nullable=True),
    Column("example_output", Text, nullable=True),
    Column("preprocessing", Text, nullable=True),
    Column("postprocessing", Text, nullable=True),
    Column("few_shot_examples", Text, nullable=True),
    Column("output_schema", Text, nullable=True),
    Column("skill_type", String(30), nullable=False, server_default=text("'prompt'")),
    Column("tags", Text, nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)
