from backend.apps.payments.providers.paypal import PayPalProvider
from backend.apps.payments.services import get_payment_provider


def test_get_payment_provider_imports_from_settings(settings):
    settings.PAYMENT_PROVIDER = "backend.apps.payments.providers.paypal.PayPalProvider"
    provider = get_payment_provider()
    assert isinstance(provider, PayPalProvider)
    assert provider.slug == "paypal"
