"""Smoke test: the core package imports."""


def test_import_caresetu() -> None:
    import caresetu

    assert caresetu.__doc__
