import agent_runtime


def test_package_version() -> None:
    assert agent_runtime.__version__ == "0.6.0"


def test_package_import() -> None:
    assert agent_runtime is not None
