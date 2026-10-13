import importlib


def test_packages_import():
    assert importlib.import_module("src")
    assert importlib.import_module("src.rag")
