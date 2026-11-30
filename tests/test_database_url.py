from app.database import normalise_url


def test_provider_addresses_get_the_psycopg_driver():
    assert normalise_url("postgres://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    assert normalise_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"


def test_other_addresses_are_left_alone():
    for url in ("postgresql+psycopg://u:p@h/db", "sqlite:///./farmlink.db", "sqlite://"):
        assert normalise_url(url) == url
