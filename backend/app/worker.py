"""Background processor for pending CSV ingestion jobs."""
import logging
import time

import psycopg2

from . import config, pipeline
from .db import connect

logger = logging.getLogger(__name__)
process_job = pipeline.process_job

_TEMPORARY_FAILURES = (
    pipeline.TemporaryFailure,
    psycopg2.OperationalError,
    psycopg2.InterfaceError,
)


def take_next_job(conn):
    """Atomically claim the oldest pending job, skipping jobs locked by other workers."""
    cur = conn.cursor()
    cur.execute(
        """with next_job as (
               select job_id
               from ingestion_jobs
               where status='pending'
               order by created_at, job_id
               for update skip locked
               limit 1
           )
           update ingestion_jobs as job
           set status='processing', started_at=now(), completed_at=null,
               total_rows=0, loaded_rows=0, skipped_rows=0, rejected_rows=0,
               returned_rows=0, message=null, error_report=null
           from next_job
           where job.job_id=next_job.job_id
           returning job.job_id"""
    )
    row = cur.fetchone()
    conn.commit()
    return row[0] if row else None


def recover_stuck_jobs(conn):
    """Requeue processing jobs whose worker lease is older than the recovery limit."""
    cur = conn.cursor()
    cur.execute(
        """update ingestion_jobs
           set status='pending', started_at=null, completed_at=null
           where status='processing'
             and started_at < now() - (%s * interval '1 minute')
           returning job_id""",
        (config.WORKER_STUCK_MINUTES,),
    )
    recovered = len(cur.fetchall())
    conn.commit()
    return recovered


def _rollback(conn):
    if conn is None:
        return
    try:
        conn.rollback()
    except psycopg2.Error:
        logger.warning("Could not roll back a failed worker transaction", exc_info=True)


def _finish_failed_job(job_id, message):
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(
            """update ingestion_jobs
               set status='failed', loaded_rows=0, skipped_rows=0, message=%s,
                   error_report='[]'::jsonb, completed_at=now()
               where job_id=%s and status='processing'""",
            (message, job_id),
        )
        cur.execute(
            """select status, total_rows, loaded_rows, skipped_rows, rejected_rows,
                      returned_rows, message, error_report
               from ingestion_jobs where job_id=%s""",
            (job_id,),
        )
        row = cur.fetchone()
        conn.commit()
        if row is None:
            raise LookupError("job disappeared while recording worker failure: %s" % job_id)
        status, total, loaded, skipped, rejected, returned, final_message, issues = row
        return {
            "job_id": job_id,
            "status": status,
            "total": total,
            "loaded": loaded,
            "skipped": skipped,
            "rejected": rejected,
            "returned": returned,
            "issues": issues or [],
            "message": final_message,
        }
    finally:
        conn.close()


def _result_with_attempts(result, attempts):
    return dict(result, attempts=attempts)


def run_once(sleep=time.sleep):
    """Recover stale work, claim one job, and process it with temporary-only retries."""
    queue_conn = connect()
    try:
        recover_stuck_jobs(queue_conn)
        job_id = take_next_job(queue_conn)
    finally:
        queue_conn.close()

    if job_id is None:
        return None

    last_error = None
    for attempt in range(1, config.WORKER_MAX_ATTEMPTS + 1):
        conn = None
        try:
            conn = connect()
            result = process_job(conn, job_id)
            if result.get("retryable"):
                last_error = result["message"]
                logger.warning(
                    "Temporary failure processing ingestion job %s (attempt %d/%d): %s",
                    job_id,
                    attempt,
                    config.WORKER_MAX_ATTEMPTS,
                    last_error,
                )
                if attempt < config.WORKER_MAX_ATTEMPTS:
                    sleep(config.WORKER_RETRY_WAIT_SECONDS * attempt)
                    continue
            else:
                return _result_with_attempts(result, attempt)
        except _TEMPORARY_FAILURES as exc:
            last_error = "%s: %s" % (type(exc).__name__, str(exc).splitlines()[0])
            _rollback(conn)
            logger.warning(
                "Temporary failure processing ingestion job %s (attempt %d/%d): %s",
                job_id,
                attempt,
                config.WORKER_MAX_ATTEMPTS,
                last_error,
            )
            if attempt < config.WORKER_MAX_ATTEMPTS:
                sleep(config.WORKER_RETRY_WAIT_SECONDS * attempt)
                continue
        except Exception as exc:
            _rollback(conn)
            logger.exception("Unexpected failure processing ingestion job %s", job_id)
            result = _finish_failed_job(
                job_id,
                "internal worker error: %s: %s"
                % (type(exc).__name__, str(exc).splitlines()[0] if str(exc) else ""),
            )
            return _result_with_attempts(result, attempt)
        finally:
            if conn is not None:
                conn.close()

    result = _finish_failed_job(
        job_id,
        "gave up after %d attempts: %s" % (config.WORKER_MAX_ATTEMPTS, last_error),
    )
    return _result_with_attempts(result, config.WORKER_MAX_ATTEMPTS)


def run_forever(sleep=time.sleep):
    """Poll continuously so the worker can be run as a separate process."""
    while True:
        try:
            result = run_once(sleep=sleep)
            if result is None:
                sleep(config.WORKER_POLL_SECONDS)
        except psycopg2.Error:
            logger.exception("Database error in ingestion worker loop")
            sleep(config.WORKER_POLL_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_forever()
