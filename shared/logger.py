# -*- coding: utf-8 -*-

"""
本地操作日志。

- 每条日志附固定字段：user / version / action / env / result / elapsed；
- 由 main.setup_logging() 初始化，写入 ~/FioriGo_logon_logs；
- 只记录事件本身，不写入 SAP 账号密码、Cookie、Token 等敏感数据；
- URL 若需入日志，必须先经脱敏，禁止带 query / fragment。
"""

from __future__ import annotations

import logging
import os
import re

from datetime import date, datetime, timedelta
from pathlib import Path

from shared.config import APP_VERSION
from shared.paths import log_dir


LOG_PREFIX = "FioriGo_logon"
KEEP_DAYS = 90
MAX_BYTES = 10 * 1024 * 1024

_DATE_RE = re.compile(r"_(\d{8})(?:_(\d+))?\.log$")


class DailyFileHandler(logging.Handler):
    """按日分文件；单文件超阈值时递增序号；自动清理超过保留期的文件。"""

    def __init__(
        self,
        directory: Path,
        prefix: str,
        keep_days: int = KEEP_DAYS,
        max_bytes: int = MAX_BYTES,
        encoding: str = "utf-8",
    ) -> None:
        super().__init__()

        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

        self.prefix = prefix
        self.keep_days = keep_days
        self.max_bytes = max_bytes
        self.encoding = encoding

        self._stream = None
        self._current_date: date | None = None
        self._current_path: Path | None = None
        self._suffix = 1

        self._open()
        self._cleanup()

    def _make_path(self, day: date, suffix: int = 1) -> Path:
        stamp = day.strftime("%Y%m%d")

        name = (
            f"{self.prefix}_{stamp}.log"
            if suffix == 1
            else f"{self.prefix}_{stamp}_{suffix}.log"
        )

        return self.directory / name

    def _open(self) -> None:
        today = date.today()
        path = self._make_path(today, 1)
        suffix = 1

        if path.exists() and path.stat().st_size >= self.max_bytes:
            suffix = 2

            while True:
                candidate = self._make_path(today, suffix)

                if not candidate.exists() or candidate.stat().st_size < self.max_bytes:
                    path = candidate
                    break

                suffix += 1

        self._suffix = suffix
        self._current_path = path
        self._current_date = today
        self._stream = path.open("a", encoding=self.encoding)

    def _cleanup(self) -> None:
        cutoff = date.today() - timedelta(days=self.keep_days)

        for path in self.directory.glob(f"{self.prefix}_*.log"):
            match = _DATE_RE.search(path.name)

            if not match:
                continue

            try:
                file_date = datetime.strptime(match.group(1), "%Y%m%d").date()
            except ValueError:
                continue

            if file_date < cutoff:
                try:
                    path.unlink()
                except OSError:
                    pass

    def emit(self, record: logging.LogRecord) -> None:
        self.acquire()

        try:
            today = date.today()

            if today != self._current_date:
                if self._stream:
                    self._stream.close()

                self._open()
                self._cleanup()

            elif (
                self._current_path
                and self._current_path.exists()
                and self._current_path.stat().st_size >= self.max_bytes
            ):
                if self._stream:
                    self._stream.close()

                self._suffix += 1
                self._current_path = self._make_path(today, self._suffix)
                self._stream = self._current_path.open("a", encoding=self.encoding)

            if self._stream:
                self._stream.write(self.format(record) + "\n")
                self._stream.flush()

        except Exception:
            self.handleError(record)

        finally:
            self.release()

    def close(self) -> None:
        if self._stream:
            try:
                self._stream.close()
            except Exception:
                pass
            self._stream = None

        super().close()


class EventAdapter(logging.LoggerAdapter):
    """为每条日志补齐固定字段，避免格式化时缺字段报错。"""

    def process(self, msg, kwargs):
        extra = dict(kwargs.get("extra") or {})

        for key, value in self.extra.items():
            extra.setdefault(key, value)

        kwargs["extra"] = extra
        return msg, kwargs


def setup_logging() -> EventAdapter:
    logger = logging.getLogger("FioriGo")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = DailyFileHandler(log_dir(), LOG_PREFIX)

        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s\t%(levelname)s\tuser=%(user)s\tver=%(version)s\t"
                "action=%(action)s\tenv=%(env)s\tresult=%(result)s\t"
                "elapsed_ms=%(elapsed)s\t%(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )

        logger.addHandler(handler)

    username = (
        os.environ.get("USERNAME")
        or os.environ.get("USER")
        or "-"
    )

    return EventAdapter(
        logger,
        {
            "user": username,
            "version": APP_VERSION,
            "action": "-",
            "env": "-",
            "result": "-",
            "elapsed": "0",
        },
    )