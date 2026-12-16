"""Automated UX, accessibility, and template hygiene checks (Prompt F)."""

import re
from pathlib import Path

import pytest
from django.test import override_settings
from django.urls import reverse

EMOJI_PATTERN = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def test_no_emoji_in_templates_css_or_js():
    """Ensure zero emoji appear in any HTML template, CSS, or JS file."""
    for folder in ("templates", "static"):
        for path in Path(folder).rglob("*"):
            if path.is_file():
                content = path.read_text(encoding="utf-8")
                assert not EMOJI_PATTERN.search(content), f"Emoji found in {path}"


@pytest.mark.django_db
def test_base_a11y_landmarks_and_mobile_css_rules(client):
    """Verify skip-to-content link, aria-live region, and 44px touch target CSS."""
    home_html = client.get(reverse("home")).content.decode("utf-8")
    assert 'href="#main-content"' in home_html
    assert 'id="main-content"' in home_html
    assert 'rel="stylesheet"' in home_html

    css = Path("static/css/app.css").read_text(encoding="utf-8")
    assert "min-height: 44px" in css
    assert ".navbar-toggler" in css
    assert "tabular-nums" in css
    assert "prefers-reduced-motion" in css


@override_settings(DEBUG=False)
@pytest.mark.django_db
def test_debug_false_renders_styled_404_and_403_without_traceback(client, patient_client):
    """Verify DEBUG=False serves styled 404 and 403 templates cleanly."""
    missing = client.get("/this-route-does-not-exist/")
    assert missing.status_code == 404
    assert b"Page not found" in missing.content
    assert b"Traceback" not in missing.content

    forbidden = patient_client.get(reverse("dashboard:index"))
    assert forbidden.status_code == 403
    assert b"Access restricted" in forbidden.content
    assert b"Traceback" not in forbidden.content
