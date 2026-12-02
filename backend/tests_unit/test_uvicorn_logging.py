import io
import logging
from datetime import datetime, timezone

from core.logger import (
    ColoredFormatter,
    PlainBrFormatter,
    br_time_converter,
    configure_uvicorn_logging,
    mask_sensitive_log_text,
)


def test_br_time_converter_converts_utc_to_brasilia():
    # 2026-12-02 12:30:00 UTC -> 02/12/26 09:30:00 (UTC-3)
    ts = datetime(2026, 12, 2, 12, 30, 0, tzinfo=timezone.utc).timestamp()
    tm = br_time_converter(None, ts)
    assert (tm.tm_year, tm.tm_mon, tm.tm_mday, tm.tm_hour, tm.tm_min) == (2026, 12, 2, 9, 30)


def test_mask_sensitive_log_text_masks_tokens_and_api_keys():
    raw = '10.0.1.33:39626 - "WebSocket /ws?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc&api_key=secreto123" 403'
    masked = mask_sensitive_log_text(raw)
    assert "token=****" in masked
    assert "api_key=****" in masked
    assert "eyJhbGciOi" not in masked
    assert "secreto123" not in masked


def test_configure_uvicorn_logging_applies_br_timestamp_and_masks_access_logs():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    uv_access = logging.getLogger("uvicorn.access")
    uv_error = logging.getLogger("uvicorn.error")

    old_access_handlers = list(uv_access.handlers)
    old_error_handlers = list(uv_error.handlers)
    try:
        uv_access.handlers = [handler]
        uv_error.handlers = [logging.StreamHandler(stream)]

        configure_uvicorn_logging()

        assert isinstance(uv_access.handlers[0].formatter, ColoredFormatter)
        assert isinstance(uv_error.handlers[0].formatter, ColoredFormatter)

        record = uv_access.makeRecord(
            name="uvicorn.access",
            level=logging.INFO,
            fn="test",
            lno=1,
            msg='%s - "%s %s HTTP/%s" %d',
            args=("10.0.1.33:39626", "GET", "/ws?token=supersecrettoken123", "1.1", 403),
            exc_info=None,
        )
        record.created = datetime(2026, 12, 2, 12, 30, 0, tzinfo=timezone.utc).timestamp()

        formatted_color = uv_access.handlers[0].formatter.format(record)
        formatted_plain = PlainBrFormatter().format(record)

        for output in (formatted_color, formatted_plain):
            assert "02/12/26 09:30:00" in output
            assert "uvicorn.access - INFO" in output
            assert "token=****" in output
            assert "supersecrettoken123" not in output
    finally:
        uv_access.handlers = old_access_handlers
        uv_error.handlers = old_error_handlers
