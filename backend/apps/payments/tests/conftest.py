import pytest


class DummyOrder:
    """Minimal order stub: PayPalProvider only needs .id and .subtotal."""

    def __init__(self, id: int = 123, subtotal: str = "49.90"):
        self.id = id
        self.subtotal = subtotal


class DummyResponse:
    def __init__(self, json_data, status_code: int = 200):
        self._json_data = json_data
        self.status_code = status_code
        self._raise_called = False

    def json(self):
        return self._json_data

    def raise_for_status(self):
        self._raise_called = True
        if self.status_code >= 400:
            # mimic requests' HTTPError without importing it
            raise Exception(f"HTTP {self.status_code}")


@pytest.fixture
def order() -> DummyOrder:
    return DummyOrder()


@pytest.fixture
def paypal_settings(settings):
    settings.PAYPAL_CLIENT_ID = "client-id"
    settings.PAYPAL_CLIENT_SECRET = "client-secret"
    settings.PAYPAL_ENV = "sandbox"
    return settings
