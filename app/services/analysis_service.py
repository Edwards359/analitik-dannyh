from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from app.services.file_service import FileService, StoredFile


logger = logging.getLogger(__name__)


class AnalysisService:
    def __init__(self, file_service: FileService) -> None:
        self.file_service = file_service

    def analyze(self, stored_file: StoredFile) -> dict[str, Any]:
        if stored_file.kind == "table":
            return self._analyze_table(stored_file)
        return self._analyze_image(stored_file)

    def _analyze_table(self, stored_file: StoredFile) -> dict[str, Any]:
        dataframe = self.file_service.read_dataframe(stored_file)
        columns = self.file_service.describe_columns(dataframe)

        numeric_frame = dataframe.select_dtypes(include=[np.number])
        stats_records: list[dict[str, str]] = []
        if not numeric_frame.empty:
            for column in numeric_frame.columns:
                series = numeric_frame[column]
                stats_records.append(
                    {
                        "Колонка": str(column),
                        "Среднее": self.file_service.format_value(series.mean(skipna=True)),
                        "Медиана": self.file_service.format_value(series.median(skipna=True)),
                        "Стд. откл.": self.file_service.format_value(series.std(skipna=True)),
                        "Мин": self.file_service.format_value(series.min(skipna=True)),
                        "Макс": self.file_service.format_value(series.max(skipna=True)),
                    }
                )

        missing_summary = []
        total_rows = max(len(dataframe), 1)
        for column in dataframe.columns:
            missing_count = int(dataframe[column].isna().sum())
            if missing_count:
                missing_summary.append(
                    {
                        "column": str(column),
                        "missing": missing_count,
                        "percent": f"{(missing_count / total_rows) * 100:.1f}%",
                    }
                )

        insights = [
            f"Найдено {len(dataframe):,} строк и {len(dataframe.columns)} колонок.".replace(",", " "),
            "Числовая статистика рассчитана с игнорированием NaN, пропуски вынесены в отдельный блок.",
        ]
        if stats_records:
            widest_spread = max(stats_records, key=lambda item: self._to_float(item["Стд. откл."]))
            insights.append(f"Наибольшая вариативность у колонки «{widest_spread['Колонка']}».")

        category_candidates = [
            item for item in columns if item["kind"] in {"categorical", "text"} and item["missing"] < len(dataframe)
        ]
        if category_candidates:
            insights.append(
                f"Колонка «{category_candidates[0]['name']}» подходит для сегментации столбчатой диаграммой."
            )

        logger.info("Completed tabular analysis for %s", stored_file.file_id)
        return {
            "kind": "table",
            "summary": {
                "rows": int(len(dataframe)),
                "columns": int(len(dataframe.columns)),
                "numeric_columns": int(len(numeric_frame.columns)),
                "missing_cells": int(dataframe.isna().sum().sum()),
            },
            "column_profile": columns,
            "stats": stats_records,
            "missing_summary": missing_summary,
            "insights": insights,
        }

    def _analyze_image(self, stored_file: StoredFile) -> dict[str, Any]:
        image = self.file_service.open_image(stored_file)
        array = np.array(image)
        grayscale = np.array(image.convert("L"))

        insights = [
            f"Разрешение изображения: {image.width}×{image.height}.",
            f"Средняя яркость: {grayscale.mean():.2f}.",
            "Для изображений доступны гистограмма, столбчатый и линейный графики по пиксельным значениям.",
        ]

        if array.ndim == 3:
            channel_names = list(image.getbands())
            stats = []
            for index, channel_name in enumerate(channel_names):
                channel = array[:, :, index]
                stats.append(
                    {
                        "Канал": channel_name,
                        "Среднее": self.file_service.format_value(float(channel.mean())),
                        "Медиана": self.file_service.format_value(float(np.median(channel))),
                        "Стд. откл.": self.file_service.format_value(float(channel.std())),
                        "Мин": self.file_service.format_value(int(channel.min())),
                        "Макс": self.file_service.format_value(int(channel.max())),
                    }
                )
        else:
            stats = [
                {
                    "Канал": "L",
                    "Среднее": self.file_service.format_value(float(grayscale.mean())),
                    "Медиана": self.file_service.format_value(float(np.median(grayscale))),
                    "Стд. откл.": self.file_service.format_value(float(grayscale.std())),
                    "Мин": self.file_service.format_value(int(grayscale.min())),
                    "Макс": self.file_service.format_value(int(grayscale.max())),
                }
            ]

        logger.info("Completed image analysis for %s", stored_file.file_id)
        return {
            "kind": "image",
            "summary": {
                "rows": image.height,
                "columns": image.width,
                "numeric_columns": len(stats),
                "missing_cells": 0,
            },
            "column_profile": [],
            "stats": stats,
            "missing_summary": [],
            "insights": insights,
        }

    def _to_float(self, value: str) -> float:
        try:
            return float(str(value).replace(" ", ""))
        except ValueError:
            return 0.0
