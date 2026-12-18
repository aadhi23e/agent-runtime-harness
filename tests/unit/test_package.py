import agent_runtime


def test_package_version() -> None:
    assert agent_runtime.__version__ == "0.7.12"


def test_package_import() -> None:
    assert agent_runtime is not None
