from __future__ import annotations

import logging

import pytest

from backend.apps.core.forms import (
    INPUT,
    StyledConfirmLoginCodeForm,
    StyledLoginForm,
    StyledRequestLoginCodeForm,
    StyledSignupForm,
)

pytestmark = pytest.mark.django_db


def test_styled_login_form_sets_input_class_and_placeholder():
    form = StyledLoginForm(data={})

    for f in form.fields.values():
        assert f.widget.attrs.get("class") == INPUT

    if "login" in form.fields:
        assert form.fields["login"].widget.attrs.get("placeholder") == "you@example.com"


def test_styled_signup_form_removes_password_fields_and_logs(caplog):
    caplog.set_level(logging.DEBUG, logger="backend.apps.core.forms")
    form = StyledSignupForm(data={})

    for f in form.fields.values():
        assert f.widget.attrs.get("class") == INPUT

    if "email" in form.fields:
        assert form.fields["email"].widget.attrs.get("placeholder") == "you@example.com"

    assert not any("password" in name.lower() for name in form.fields.keys())

    assert any("Removed password fields" in r.message for r in caplog.records)


def test_styled_request_login_code_sets_placeholders():
    form = StyledRequestLoginCodeForm(data={})

    for f in form.fields.values():
        assert f.widget.attrs.get("class") == INPUT

    if "email" in form.fields:
        assert form.fields["email"].widget.attrs.get("placeholder") == "you@example.com"
    if "login" in form.fields:
        assert form.fields["login"].widget.attrs.get("placeholder") == "you@example.com"


def test_styled_confirm_login_code_sets_code_attrs():
    form = StyledConfirmLoginCodeForm(data={})

    for f in form.fields.values():
        assert f.widget.attrs.get("class") == INPUT

    if "code" in form.fields:
        attrs = form.fields["code"].widget.attrs
        assert attrs["placeholder"] == "123456"
        assert attrs["inputmode"] == "numeric"
        assert attrs["autocomplete"] == "one-time-code"
