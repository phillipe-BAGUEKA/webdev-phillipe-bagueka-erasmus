"""Checks for the browser-only suggestion focus probe."""

from datetime import date
from types import SimpleNamespace

from django.http import HttpResponse

from tests import browser_ai_demo


def test_focus_probe_is_present_only_on_simulated_labs(monkeypatch) -> None:
    monkeypatch.setattr(browser_ai_demo, "mode", lambda: "success")
    monkeypatch.setitem(browser_ai_demo.STATE, "day", date(2030, 1, 7))
    html = '<body><input id="booking-date" type="date" required></body>'
    middleware = browser_ai_demo.SimulationMiddleware(
        lambda request: HttpResponse(html),
    )

    lab_page = middleware(SimpleNamespace(path="/labs"))
    assert "SIMULATION LOCALE" in lab_page.content.decode()
    assert "__testAiFocusAtSuggestion" in lab_page.content.decode()

    other_page = middleware(SimpleNamespace(path="/login"))
    assert "__testAiFocusAtSuggestion" not in other_page.content.decode()
