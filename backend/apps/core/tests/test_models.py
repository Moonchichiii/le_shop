from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from backend.apps.core.models import HeroSlide

pytestmark = pytest.mark.django_db


def test_hero_slide_str():
    slide = HeroSlide(title="Handcrafted", order=2, is_active=True)
    assert str(slide) == "Handcrafted (Order: 2)"


def test_hero_slide_image_url_empty_when_no_image():
    slide = HeroSlide(title="X", order=0, is_active=True)
    slide.image = ""  # no image
    assert slide.image_url == ""


def test_hero_slide_image_url_builds_url_when_image_present():
    slide = HeroSlide(title="X", order=0, is_active=True)

    img = MagicMock()
    img.build_url.return_value = "https://example.com/img.webp"
    slide.image = img

    assert slide.image_url == "https://example.com/img.webp"
    img.build_url.assert_called_once()
