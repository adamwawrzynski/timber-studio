import pytest

from src.references.guard import BlockedUrl, check_url

PUBLIC = "93.184.216.34"
HOSTS = {
    "example.com": [PUBLIC],
    "mixed.example": [PUBLIC, "10.0.0.7"],
    "rebind.example": ["127.0.0.1"],
    "empty.example": [],
}


def resolver(host: str, port: int) -> list[str]:
    return HOSTS.get(host, [])


@pytest.mark.requirement("REFERENCES-002.S1")
@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
        "ftp://example.com/x",
        "http://localhost:8000/",
        "http://printer.local/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://2130706433/",
        "http://0x7f.0.0.1/",
        "http://0177.0.0.1/",
        "http://10.0.0.5/",
        "http://100.64.0.1/",
        "http://[fe80::1]/",
        "http://[64:ff9b::7f00:1]/",
        "https://user:pw@example.com/",
        "http://example.com:8080/",
        "http://empty.example/",
        "https:///nohost",
        "not a url",
    ],
)
def test_dangerous_targets_are_refused_with_a_reason(url: str) -> None:
    with pytest.raises(BlockedUrl) as info:
        check_url(url, resolver)
    assert str(info.value).strip()


@pytest.mark.requirement("REFERENCES-002.S2")
def test_hostname_with_a_private_address_is_refused() -> None:
    for host in ("mixed.example", "rebind.example"):
        with pytest.raises(BlockedUrl):
            check_url(f"https://{host}/", resolver)


@pytest.mark.requirement("REFERENCES-002.S3")
def test_public_https_url_is_accepted() -> None:
    checked = check_url("https://example.com/table", resolver)
    assert (checked.host, checked.port, checked.addresses) == (
        "example.com",
        443,
        [PUBLIC],
    )
