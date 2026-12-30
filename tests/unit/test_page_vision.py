import pytest

from docsmind.agent.tools.change import _vision_failure


class _ApiError(Exception):
    def __init__(self, status_code, body):
        super().__init__("api error")
        self.status_code, self.body = status_code, body


@pytest.mark.parametrize(
    ("body", "status", "expected"),
    [
        ({"message": "Request was rejected."}, 400, "The vision model m rejected the image (400): Request was rejected."),
        ({"error": {"message": "no access"}}, 403, "The vision model m failed (403): no access."),
        (None, 500, "The vision model m failed (500)."),
    ],
)
def test_vision_failure_names_status_and_provider_message(body, status, expected):
    assert _vision_failure(_ApiError(status, body), "m") == expected


def test_vision_failure_without_a_response():
    assert _vision_failure(TimeoutError(), "m") == "The vision model m could not be reached (TimeoutError)."
