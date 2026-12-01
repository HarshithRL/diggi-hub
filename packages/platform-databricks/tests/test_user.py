from types import SimpleNamespace

import pytest

from platform_databricks.auth import AuthError
from platform_databricks.user import _public_sdk_message, identity_fields, identity_from_user


def test_identity_from_user_primary_email_wins():
    me = SimpleNamespace(
        user_name="other@example.com",
        display_name="Ada Lovelace",
        emails=[
            SimpleNamespace(value="secondary@example.com", primary=False),
            SimpleNamespace(value="ada@example.com", primary=True),
        ],
    )
    assert identity_from_user(me) == {
        "display_name": "Ada Lovelace",
        "email": "ada@example.com",
    }


def test_identity_from_user_falls_back_to_user_name_with_at():
    me = SimpleNamespace(user_name="ada@example.com", display_name="", emails=[])
    assert identity_from_user(me) == {
        "display_name": "ada@example.com",
        "email": "ada@example.com",
    }


def test_identity_from_user_raises_when_nothing_usable():
    me = SimpleNamespace(user_name="ada", display_name="", emails=[])
    with pytest.raises(AuthError):
        identity_from_user(me)


def test_identity_fields_two_word_name():
    fields = identity_fields({"display_name": "Ada Lovelace", "email": "ada@example.com"})
    assert fields["initials"] == "AL"
    assert fields["given_name"] == "Ada"
    assert fields["display_name"] == "Ada Lovelace"
    assert fields["preferred_username"] == "Ada Lovelace"
    assert fields["email"] == "ada@example.com"


def test_identity_fields_one_word_name():
    fields = identity_fields({"display_name": "Ada", "email": "ada@example.com"})
    assert fields["initials"] == "AD"
    assert fields["given_name"] == "Ada"


def test_identity_fields_empty_name():
    fields = identity_fields({"display_name": "  ", "email": ""})
    assert fields["initials"] == "?"
    assert fields["given_name"] == ""
    assert fields["display_name"] == ""
    assert fields["email"] == ""


def test_public_sdk_message_redacts_secrets():
    exc = Exception(
        "failed dapi123abc bearer secret and x-forwarded-access-token=abc"
    )
    message = _public_sdk_message(exc).lower()
    assert "dapi" not in message
    assert "bearer " not in message
    assert "x-forwarded-access-token" not in message
