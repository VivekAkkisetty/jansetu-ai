import pytest
from google.genai import errors

from backend.models.gemini_client import MAX_ATTEMPTS, call_with_retry


def failing(exc_list, result="ok"):
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        if exc_list:
            raise exc_list.pop(0)
        return result

    return fn, calls


def server_error():
    return errors.ServerError(503, {"error": {"message": "unavailable"}})


def client_error(code):
    return errors.ClientError(code, {"error": {"message": "x"}})


def test_retries_temporary_server_error_then_succeeds():
    waits = []
    fn, calls = failing([server_error()])
    assert call_with_retry(fn, sleep=waits.append) == ("ok", 2)
    assert waits == [2]


def test_retries_rate_limit_429():
    fn, _ = failing([client_error(429), client_error(429)])
    assert call_with_retry(fn, sleep=lambda s: None) == ("ok", 3)


def test_does_not_retry_bad_request():
    fn, calls = failing([client_error(400)])
    with pytest.raises(errors.ClientError):
        call_with_retry(fn, sleep=lambda s: None)
    assert calls["n"] == 1


def test_gives_up_after_max_attempts():
    fn, calls = failing([server_error() for _ in range(MAX_ATTEMPTS)])
    with pytest.raises(errors.ServerError):
        call_with_retry(fn, sleep=lambda s: None)
    assert calls["n"] == MAX_ATTEMPTS
