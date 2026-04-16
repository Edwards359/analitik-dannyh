from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.services.file_service import StoredFile


class ExportService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def generate_markdown_summary(
        self,
        conversation_id: str,
        messages: list[dict[str, Any]],
        stored_file: StoredFile | None = None,
        analysis: dict[str, Any] | None = None,
        charts: list[dict[str, Any]] | None = None,
    ) -> dict[str, str]:
        self.settings.output_dir.mkdir(parents=True, exist_ok=True)
        file_name = self._build_file_name(conversation_id)
        output_path = self.settings.output_dir / file_name

        lines = [
            "# Сводка чата",
            "",
            f"- Идентификатор чата: `{conversation_id}`",
            f"- Создано: {datetime.now(tz=UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ]

        if stored_file:
            kind_ru = {"table": "таблица", "image": "изображение"}.get(stored_file.kind, stored_file.kind)
            lines.extend(
                [
                    f"- Активный файл: `{stored_file.original_name}`",
                    f"- Тип файла: `{kind_ru}`",
                ]
            )

        if analysis:
            summary = analysis.get("summary", {})
            lines.extend(
                [
                    "",
                    "## Снимок анализа",
                    "",
                    f"- Строк / высота: {summary.get('rows', 0)}",
                    f"- Колонок / ширина: {summary.get('columns', 0)}",
                    f"- Числовых показателей: {summary.get('numeric_columns', 0)}",
                    f"- Пропущенных ячеек: {summary.get('missing_cells', 0)}",
                ]
            )
            insights = analysis.get("insights", [])[:5]
            if insights:
                lines.extend(["", "## Основные выводы", ""])
                lines.extend([f"- {insight}" for insight in insights])

        if charts:
            lines.extend(["", "## Сохранённые графики", ""])
            lines.extend([f"- `{chart['file_name']}`" for chart in charts])

        transcript = messages[-8:]
        if transcript:
            lines.extend(["", "## Последние сообщения", ""])
            role_ru = {"user": "Пользователь", "assistant": "Ассистент"}
            for message in transcript:
                role_key = str(message.get("role", "assistant")).lower()
                role = role_ru.get(role_key, role_key)
                text = str(message.get("text", "")).strip() or "(пусто)"
                lines.append(f"### {role}")
                lines.append("")
                lines.append(text)
                lines.append("")

        output_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
        return {
            "title": "Сводка в Markdown",
            "kind": "export",
            "file_name": file_name,
            "storage_url": f"/storage/outputs/{file_name}",
            "download_url": f"/download/{file_name}",
            "description": "Markdown-файл с краткой сводкой и последними сообщениями чата.",
        }

    def _build_file_name(self, conversation_id: str) -> str:
        timestamp = datetime.now(tz=UTC).strftime("%Y%m%d%H%M%S")
        safe_prefix = Path(conversation_id).name
        return f"{safe_prefix}__summary__{timestamp}.md"
