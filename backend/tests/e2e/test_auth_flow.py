import re

import pytest
from django.core import mail
from django.test.utils import override_settings
from playwright.sync_api import Page, expect

from backend.apps.orders.models import Order
from backend.apps.orders.signing import sign_order_id
from backend.tests.e2e.utils import create_product, create_verified_user

LOGIN_URL = "/accounts/login/"
LOGOUT_URL = "/accounts/logout/"
CONFIRM_URL_GLOB = "**/accounts/login/code/confirm/**"


def _extract_login_code_from_outbox() -> str:
    """
    Extract the login code from the latest allauth email.

    We look for a 6-character alphanumeric token in subject+body.
    Adjust regex if your allauth code length differs.
    """
    assert mail.outbox, "No email was sent (mail.outbox is empty)."

    msg = mail.outbox[-1]
    haystack = f"{msg.subject}\n{msg.body}"

    match = re.search(r"\b([A-Za-z0-9]{6})\b", haystack)
    assert match, f"Could not find a 6-character login code in email:\n\n{haystack}"
    return match.group(1)


def _submit_first_form(page: Page) -> None:
    page.locator("form button[type='submit'], form input[type='submit']").first.click()


def _login_by_code(page: Page, *, base_url: str, email: str) -> None:
    # 1) Request code
    page.goto(f"{base_url}{LOGIN_URL}")
    page.wait_for_selector("input[name='login']")
    page.fill("input[name='login']", email)
    _submit_first_form(page)

    # 2) Confirm code
    page.wait_for_url(CONFIRM_URL_GLOB)
    code = _extract_login_code_from_outbox()
    page.wait_for_selector("input[name='code']")
    page.fill("input[name='code']", code)
    _submit_first_form(page)

    # Let redirects + session settle
    page.wait_for_load_state("networkidle")


def _logout(page: Page, *, base_url: str) -> None:
    """
    Reliable logout for allauth when ACCOUNT_LOGOUT_ON_GET = False.

    This navigates to logout page and submits the logout form (POST).
    """
    page.goto(f"{base_url}{LOGOUT_URL}")
    _submit_first_form(page)
    page.wait_for_load_state("networkidle")


@pytest.mark.django_db
@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    ACCOUNT_LOGIN_METHODS={"email"},
    ACCOUNT_EMAIL_VERIFICATION="none",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
def test_cart_session_persistence_across_auth(page: Page, live_server):
    product = create_product()
    create_verified_user(email="merge@test.com", password=None)

    # Guest adds item
    page.goto(f"{live_server.url}{product.get_absolute_url()}")
    page.locator("button:has-text('Add to cart')").click()
    expect(page.get_by_test_id("cart-count")).to_have_text("1")

    # Login (passwordless code)
    _login_by_code(page, base_url=live_server.url, email="merge@test.com")

    # Cart should still be there after auth
    page.goto(f"{live_server.url}/")
    expect(page.get_by_test_id("cart-count")).to_have_text("1")

    # Logout (stable: POST logout)
    _logout(page, base_url=live_server.url)

    # Back home as guest — cart badge should be hidden/empty
    page.goto(f"{live_server.url}/")
    expect(page.get_by_test_id("cart-count")).to_be_hidden()


@pytest.mark.django_db
@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    ACCOUNT_EMAIL_VERIFICATION="none",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
def test_security_order_isolation(page: Page, live_server):
    user_a = create_verified_user(email="a@test.com", password=None)
    order_a = Order.objects.create(user=user_a, email="a@test.com", status="paid")

    token = sign_order_id(order_a.id)
    guest_link = f"{live_server.url}/orders/order/receipt/{token}/"

    create_verified_user(email="b@test.com", password=None)

    # Login as user B (passwordless)
    _login_by_code(page, base_url=live_server.url, email="b@test.com")

    # User B should not access User A receipt
    response = page.goto(guest_link)
    assert response is not None, "No response received from page.goto"
    assert response.status == 404
