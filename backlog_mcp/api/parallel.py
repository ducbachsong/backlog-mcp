"""parallel.py: runs one job for each of several keys at once, for the tools that take a list of issue keys."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from .. import config
from ..json_names import ERROR_KEY
from ..structures.parallel_outcome import ParallelOutcome
from .secrets import scrub_secrets


def run_in_parallel(keys: list, job: Callable[[Any], Any]) -> dict:
    """Runs the job on every key at once, and returns each key's result; a key whose job failed gets {'error': message}."""
    if not keys:
        return {}
    max_workers = config.SERVER_CONFIG.get_parallel_workers()
    key_count = len(keys)
    worker_count = min(key_count, max_workers)
    results = {}
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = {}
        for key in keys:
            futures[key] = executor.submit(_run_job, job, key)
        for key in keys:
            future = futures[key]
            results[key] = future.result()
    return results


def split_results(keys: list, results: dict) -> ParallelOutcome:
    """Returns the results of run_in_parallel split into the keys the job worked for and the keys it failed for."""
    parallel_outcome = ParallelOutcome()
    for key in keys:
        result = results[key]
        if isinstance(result, dict) and ERROR_KEY in result:
            parallel_outcome.add_failure(key, result[ERROR_KEY])
        else:
            parallel_outcome.add_success(key, result)
    return parallel_outcome


def _run_job(job: Callable[[Any], Any], key: Any) -> Any:
    """Returns the job's result for one key, or {'error': message} when it failed, so the other keys go on."""
    try:
        return job(key)
    except Exception as error:
        message = scrub_secrets(error)
        return {ERROR_KEY: message}
