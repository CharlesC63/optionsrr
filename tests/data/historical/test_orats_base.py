"""Tests for src/optionsr/data/historical/_orats_base.py — PR-P.0.7.1.

Covers:
  - _write_parquet_s3: happy path writes local staging file AND uploads to S3.
  - _write_parquet_s3: on simulated S3 failure (3 attempts), local file
    survives at /tmp/optionsrr-backfill/..., ERROR is logged with recovery
    command, and the function returns rather than raising.
  - _get_s3_client: module-level cache means the Session/client constructor
    is called exactly once across two write calls.
  - Retry backoff: the upload loop waits [2, 4, 8] seconds between attempts
    (verified by patching time.sleep).

No live AWS calls.  S3 interactions are mocked via unittest.mock.
"""

from __future__ import annotations

import logging
from unittest.mock import MagicMock, patch

import pandas as pd

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_df(rows: int = 3) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 1}" for i in range(rows)],
            "ticker": ["SPY"] * rows,
            "gex_total": [-376_200.0] * rows,
        }
    )


def _reset_s3_cache() -> None:
    """Reset the module-level _S3_CLIENT cache between tests."""
    import optionsr.data.historical._orats_base as base

    base._S3_CLIENT = None


# ---------------------------------------------------------------------------
# Two-phase write: happy path
# ---------------------------------------------------------------------------


class TestWriteParquetS3HappyPath:
    def test_local_staging_file_written(self, tmp_path, monkeypatch, caplog):
        """Phase A: the parquet is written to /tmp/optionsrr-backfill/<key>."""
        import optionsr.data.historical._orats_base as base

        _reset_s3_cache()
        staging_root = tmp_path / "staging"
        monkeypatch.setattr(base, "_LOCAL_STAGING_ROOT", staging_root)

        mock_s3 = MagicMock()
        mock_s3.put_object.return_value = {}
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        df = _make_df()
        base._write_parquet_s3(df, "my-bucket", "historical/SPY/test.parquet")

        local_path = staging_root / "historical/SPY/test.parquet"
        assert local_path.exists(), "Local staging file must be written in Phase A"
        read_back = pd.read_parquet(local_path)
        assert len(read_back) == len(df)

    def test_s3_put_object_called(self, tmp_path, monkeypatch):
        """Phase B: put_object is called once on the cached S3 client."""
        import optionsr.data.historical._orats_base as base

        _reset_s3_cache()
        staging_root = tmp_path / "staging"
        monkeypatch.setattr(base, "_LOCAL_STAGING_ROOT", staging_root)

        mock_s3 = MagicMock()
        mock_s3.put_object.return_value = {}
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        df = _make_df()
        base._write_parquet_s3(df, "my-bucket", "historical/SPY/test.parquet")

        mock_s3.put_object.assert_called_once()
        call_kwargs = mock_s3.put_object.call_args
        assert call_kwargs.kwargs["Bucket"] == "my-bucket"
        assert call_kwargs.kwargs["Key"] == "historical/SPY/test.parquet"


# ---------------------------------------------------------------------------
# Two-phase write: S3 failure path
# ---------------------------------------------------------------------------


class TestWriteParquetS3Failure:
    def test_local_file_survives_on_s3_failure(self, tmp_path, monkeypatch):
        """Local staging file must exist even when all S3 upload attempts fail."""
        import optionsr.data.historical._orats_base as base

        _reset_s3_cache()
        staging_root = tmp_path / "staging"
        monkeypatch.setattr(base, "_LOCAL_STAGING_ROOT", staging_root)

        mock_s3 = MagicMock()
        mock_s3.put_object.side_effect = OSError("simulated S3 failure")
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)
        monkeypatch.setattr("time.sleep", lambda _: None)

        df = _make_df()
        # Must not raise — returns instead.
        base._write_parquet_s3(df, "my-bucket", "historical/SPY/test.parquet")

        local_path = staging_root / "historical/SPY/test.parquet"
        assert local_path.exists(), "Local file must survive after S3 failure"

    def test_error_logged_with_recovery_command(self, tmp_path, monkeypatch, caplog):
        """ERROR log must include the recovery command string."""
        import optionsr.data.historical._orats_base as base

        _reset_s3_cache()
        staging_root = tmp_path / "staging"
        monkeypatch.setattr(base, "_LOCAL_STAGING_ROOT", staging_root)

        mock_s3 = MagicMock()
        mock_s3.put_object.side_effect = OSError("simulated S3 failure")
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)
        monkeypatch.setattr("time.sleep", lambda _: None)

        df = _make_df()
        with caplog.at_level(logging.ERROR, logger="optionsr.data.historical._orats_base"):
            base._write_parquet_s3(df, "my-bucket", "historical/SPY/test.parquet")

        error_messages = [r.message for r in caplog.records if r.levelno == logging.ERROR]
        assert error_messages, "Expected at least one ERROR log record"
        combined = " ".join(error_messages)
        assert (
            "python -m optionsr.data.historical upload" in combined
        ), f"Recovery command not found in ERROR log: {combined}"

    def test_does_not_raise_on_s3_failure(self, tmp_path, monkeypatch):
        """Function must return (not raise) when all S3 upload attempts fail."""
        import optionsr.data.historical._orats_base as base

        _reset_s3_cache()
        staging_root = tmp_path / "staging"
        monkeypatch.setattr(base, "_LOCAL_STAGING_ROOT", staging_root)

        mock_s3 = MagicMock()
        mock_s3.put_object.side_effect = RuntimeError("network gone")
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)
        monkeypatch.setattr("time.sleep", lambda _: None)

        df = _make_df()
        # Should not raise.
        result = base._write_parquet_s3(df, "my-bucket", "historical/SPY/test.parquet")
        assert result is None  # explicit return, not an exception path

    def test_retry_waits_called_with_correct_sequence(self, tmp_path, monkeypatch):
        """time.sleep must be called with [2, 4, 8] between upload attempts."""
        import optionsr.data.historical._orats_base as base

        _reset_s3_cache()
        staging_root = tmp_path / "staging"
        monkeypatch.setattr(base, "_LOCAL_STAGING_ROOT", staging_root)

        mock_s3 = MagicMock()
        mock_s3.put_object.side_effect = OSError("always fails")
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)

        sleep_calls: list[float] = []
        monkeypatch.setattr("time.sleep", lambda s: sleep_calls.append(s))

        df = _make_df()
        base._write_parquet_s3(df, "my-bucket", "historical/SPY/test.parquet")

        assert sleep_calls == [2, 4, 8], f"Expected sleep sequence [2, 4, 8], got {sleep_calls}"

    def test_put_object_called_three_times(self, tmp_path, monkeypatch):
        """put_object must be attempted exactly 3 times before giving up."""
        import optionsr.data.historical._orats_base as base

        _reset_s3_cache()
        staging_root = tmp_path / "staging"
        monkeypatch.setattr(base, "_LOCAL_STAGING_ROOT", staging_root)

        mock_s3 = MagicMock()
        mock_s3.put_object.side_effect = OSError("always fails")
        monkeypatch.setattr(base, "_S3_CLIENT", mock_s3)
        monkeypatch.setattr("time.sleep", lambda _: None)

        df = _make_df()
        base._write_parquet_s3(df, "my-bucket", "historical/SPY/test.parquet")

        assert (
            mock_s3.put_object.call_count == 3
        ), f"Expected 3 upload attempts, got {mock_s3.put_object.call_count}"


# ---------------------------------------------------------------------------
# Module-level S3 client cache
# ---------------------------------------------------------------------------


class TestS3ClientCache:
    def test_client_constructed_once_across_two_writes(self, tmp_path, monkeypatch):
        """Calling _write_parquet_s3 twice must invoke the boto3 Session constructor once."""
        import optionsr.data.historical._orats_base as base

        _reset_s3_cache()
        staging_root = tmp_path / "staging"
        monkeypatch.setattr(base, "_LOCAL_STAGING_ROOT", staging_root)

        mock_s3 = MagicMock()
        mock_s3.put_object.return_value = {}
        session_call_count = [0]

        def fake_session(*args, **kwargs):
            session_call_count[0] += 1
            mock_sess = MagicMock()
            mock_sess.client.return_value = mock_s3
            return mock_sess

        with patch("boto3.Session", fake_session):
            _reset_s3_cache()  # ensure clean slate inside the patch context
            base._write_parquet_s3(_make_df(), "bucket", "key1.parquet")
            base._write_parquet_s3(_make_df(), "bucket", "key2.parquet")

        assert session_call_count[0] == 1, (
            f"boto3.Session should be constructed once (cached), "
            f"but was called {session_call_count[0]} times"
        )
        _reset_s3_cache()  # clean up after test

    def test_get_s3_client_returns_same_object(self, monkeypatch):
        """_get_s3_client must return the identical object on repeated calls."""
        import optionsr.data.historical._orats_base as base

        mock_s3 = MagicMock()

        def fake_session(*args, **kwargs):
            mock_sess = MagicMock()
            mock_sess.client.return_value = mock_s3
            return mock_sess

        with patch("boto3.Session", fake_session):
            _reset_s3_cache()
            client_a = base._get_s3_client()
            client_b = base._get_s3_client()

        assert client_a is client_b, "Cached client must be the same object"
        _reset_s3_cache()
