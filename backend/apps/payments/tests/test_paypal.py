import pytest

from backend.apps.payments.providers.paypal import (
    PayPalProvider,
    _capture_paypal_order,
    _create_paypal_order,
    _get_access_token,
    _paypal_config,
)

from .conftest import DummyResponse


def test_paypal_config_sandbox(paypal_settings):
    cfg = _paypal_config()
    assert cfg.base_url == "https://api-m.sandbox.paypal.com"
    assert cfg.client_id == "client-id"
    assert cfg.client_secret == "client-secret"


def test_paypal_config_live(paypal_settings):
    paypal_settings.PAYPAL_ENV = "live"
    cfg = _paypal_config()
    assert cfg.base_url == "https://api-m.paypal.com"


def test_get_access_token_posts_oauth(monkeypatch, paypal_settings):
    calls = {}

    def fake_post(url, auth=None, data=None, timeout=None, headers=None, json=None):
        calls["url"] = url
        calls["auth"] = auth
        calls["data"] = data
        calls["timeout"] = timeout
        return DummyResponse({"access_token": "tok_123"})

    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal.requests.post", fake_post
    )

    token = _get_access_token()
    assert token == "tok_123"
    assert calls["url"].endswith("/v1/oauth2/token")
    assert calls["auth"] == ("client-id", "client-secret")
    assert calls["data"] == {"grant_type": "client_credentials"}
    assert calls["timeout"] == 20


def test_create_paypal_order_builds_payload_and_auth(monkeypatch, paypal_settings):
    # Avoid testing oauth again here: patch token function
    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal._get_access_token",
        lambda: "tok_abc",
    )

    calls = {}

    def fake_post(url, headers=None, json=None, timeout=None, auth=None, data=None):
        calls["url"] = url
        calls["headers"] = headers
        calls["json"] = json
        calls["timeout"] = timeout
        return DummyResponse({"id": "PAYPAL_ORDER_ID", "links": []})

    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal.requests.post", fake_post
    )

    data = _create_paypal_order(
        total_eur="49.90",
        reference_id="123",
        return_url="https://example.com/return",
        cancel_url="https://example.com/cancel",
    )

    assert data["id"] == "PAYPAL_ORDER_ID"
    assert calls["url"].endswith("/v2/checkout/orders")
    assert calls["timeout"] == 20
    assert calls["headers"]["Authorization"] == "Bearer tok_abc"
    assert calls["headers"]["Content-Type"] == "application/json"

    payload = calls["json"]
    assert payload["intent"] == "CAPTURE"
    assert payload["purchase_units"][0]["reference_id"] == "123"
    assert payload["purchase_units"][0]["amount"] == {
        "currency_code": "EUR",
        "value": "49.90",
    }
    assert payload["application_context"]["return_url"] == "https://example.com/return"
    assert payload["application_context"]["cancel_url"] == "https://example.com/cancel"


def test_capture_paypal_order_posts_capture(monkeypatch, paypal_settings):
    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal._get_access_token",
        lambda: "tok_abc",
    )

    calls = {}

    def fake_post(url, headers=None, timeout=None, json=None, auth=None, data=None):
        calls["url"] = url
        calls["headers"] = headers
        calls["timeout"] = timeout
        return DummyResponse({"status": "COMPLETED"})

    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal.requests.post", fake_post
    )

    data = _capture_paypal_order("ORDER123")
    assert data["status"] == "COMPLETED"
    assert calls["url"].endswith("/v2/checkout/orders/ORDER123/capture")
    assert calls["headers"]["Authorization"] == "Bearer tok_abc"
    assert calls["headers"]["Content-Type"] == "application/json"
    assert calls["timeout"] == 20


def test_provider_create_payment_extracts_approve_link(
    monkeypatch, paypal_settings, order
):
    def fake_create(*, total_eur, reference_id, return_url, cancel_url):
        assert total_eur == str(order.subtotal)
        assert reference_id == str(order.id)
        return {
            "id": "PPID_1",
            "links": [
                {"rel": "self", "href": "https://api.example/self"},
                {
                    "rel": "approve",
                    "href": "https://www.paypal.com/checkoutnow?token=PPID_1",
                },
            ],
        }

    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal._create_paypal_order", fake_create
    )

    provider = PayPalProvider()
    res = provider.create_payment(
        order=order,
        return_url="https://example.com/return",
        cancel_url="https://example.com/cancel",
    )

    assert res.approved is True
    assert res.provider_order_id == "PPID_1"
    assert res.redirect_url == "https://www.paypal.com/checkoutnow?token=PPID_1"


def test_provider_create_payment_redirect_url_none_when_missing(
    monkeypatch, paypal_settings, order
):
    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal._create_paypal_order",
        lambda **kwargs: {"id": "PPID_2", "links": [{"rel": "self", "href": "x"}]},
    )

    provider = PayPalProvider()
    res = provider.create_payment(
        order=order,
        return_url="https://example.com/return",
        cancel_url="https://example.com/cancel",
    )

    assert res.approved is True
    assert res.provider_order_id == "PPID_2"
    assert res.redirect_url is None


def test_provider_capture_payment_extracts_capture_id(monkeypatch, paypal_settings):
    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal._capture_paypal_order",
        lambda _id: {
            "purchase_units": [{"payments": {"captures": [{"id": "CAPTURE_999"}]}}]
        },
    )

    provider = PayPalProvider()
    res = provider.capture_payment(provider_order_id="ORDER_ABC")

    assert res.approved is True
    assert res.capture_id == "CAPTURE_999"


def test_provider_capture_payment_raises_on_unexpected_payload(
    monkeypatch, paypal_settings
):
    # This documents the current behavior: KeyError/IndexError bubbles up.
    monkeypatch.setattr(
        "backend.apps.payments.providers.paypal._capture_paypal_order",
        lambda _id: {"purchase_units": []},
    )

    provider = PayPalProvider()
    with pytest.raises((KeyError, IndexError, TypeError)):
        provider.capture_payment(provider_order_id="ORDER_ABC")
