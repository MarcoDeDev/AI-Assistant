from app.tools.provider import ToolProvider


def test_tool_provider_defines_required_operations() -> None:
    assert ToolProvider.__abstractmethods__ == {
        "provider_name",
        "list_tools",
        "execute",
    }