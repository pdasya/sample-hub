import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from procrastinate.jobs import Job

from sample_hub_api.shared.jobs import RETRY_DELAYS, RetryWithPauses


def _job(attempts: int) -> Job:
    return Job(
        id=1,
        queue="default",
        lock=None,
        queueing_lock=None,
        task_name="invented",
        attempts=attempts,
    )


@pytest.mark.parametrize("attempts", range(len(RETRY_DELAYS)))
def test_pauses_grow(attempts: int) -> None:
    decision = RetryWithPauses().get_retry_decision(exception=OSError(), job=_job(attempts))

    assert decision is not None and decision.retry_at is not None
    pause = decision.retry_at - datetime.now(UTC)
    assert abs(pause - RETRY_DELAYS[attempts]) < timedelta(seconds=5)
    assert list(RETRY_DELAYS) == sorted(RETRY_DELAYS)


def test_job_is_given_up_after_almost_a_day() -> None:
    last = len(RETRY_DELAYS)

    assert RetryWithPauses().get_retry_decision(exception=OSError(), job=_job(last)) is None
    assert timedelta(hours=20) < sum(RETRY_DELAYS, timedelta()) < timedelta(days=1)


def test_stopping_the_worker_is_no_failure_of_the_job() -> None:
    decision = RetryWithPauses().get_retry_decision(
        exception=asyncio.CancelledError(), job=_job(len(RETRY_DELAYS))
    )

    assert decision is not None and decision.retry_at is None
