import pytest

from mini_me.masking import has_secret, load_names, mask


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("call 98765 43210", "call [PHONE]"),
        ("call +91 98765-43210 now", "call [PHONE] now"),
        ("(555) 010-1234", "[PHONE]"),
        ("mail a.b@example.com", "mail [EMAIL]"),
        ("pay asha@okbank", "pay [PAYMENT_ID]"),
        ("see https://example.com/a?b=1 ok", "see [LINK] ok"),
        ("card 4111 1111 1111 1111", "card [ACCOUNT]"),
        ("a/c 123456789012", "a/c [ACCOUNT]"),
    ],
)
def test_personal_details_are_hidden(text, masked):
    assert mask(text) == masked


@pytest.mark.parametrize(
    "text",
    ["11 baje milte hain", "2026-12-28 ko", "70% ho gaya", "5000 bhej de", "4:50 pe", "@home"],
)
def test_ordinary_text_is_left_alone(text):
    assert mask(text) == text


def test_listed_names_are_hidden_as_whole_words():
    names = ["Asha", "Asha Rao"]
    assert mask("asha rao and ASHA, not Ashanti", names) == "[NAME] and [NAME], not Ashanti"


def test_names_come_from_the_private_folder(tmp_path):
    assert load_names(tmp_path) == []
    (tmp_path / "names.txt").write_text("Asha\n\n  Ravi \n")
    assert load_names(tmp_path) == ["Asha", "Ravi"]


@pytest.mark.parametrize(
    "text",
    [
        "password hai Tiger@123",
        "password: tiger",
        "your OTP is 482913",
        "482913 is your OTP",
        "pin 4821",
        "sk-abcdefghijklmnop1234",
        "AKIAIOSFODNN7EXAMPLE",
        "-----BEGIN RSA PRIVATE KEY-----",
        "aB3dE5fG7hI9jK1lM3nO5pQ7",
    ],
)
def test_secrets_are_found(text):
    assert has_secret(text)


@pytest.mark.parametrize(
    "text",
    ["password bhool gaya", "wifi ka password kya hai?", "otp aaya?", "kal 11 baje", "haaaaan"],
)
def test_talking_about_passwords_is_fine(text):
    assert not has_secret(text)
