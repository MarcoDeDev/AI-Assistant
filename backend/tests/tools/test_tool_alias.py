import re

import pytest

from app.tools.tool_alias import create_tool_alias


def test_alias_has_stable_expected_value() -> None:
    assert create_tool_alias(
        "local",
        "double",
    ) == "t_local_double_d4809713bf4e22a9"


@pytest.mark.parametrize(
    ("provider_name", "tool_name"),
    (
        ("local", "double"),
        ("9-provider", "Search.Documents:v2"),
        ("Wissensquelle", "über_daten_suchen"),
        ("🚀", "☀"),
    ),
)
def test_alias_matches_portable_naming_convention(
    provider_name: str,
    tool_name: str,
) -> None:
    alias = create_tool_alias(
        provider_name,
        tool_name,
    )

    assert re.fullmatch(
        r"[a-z][a-z0-9_]{0,63}",
        alias,
    ) is not None
    assert alias.startswith("t_")


def test_long_names_preserve_hash_and_length_limit() -> None:
    alias = create_tool_alias(
        "provider" * 20,
        "tool" * 40,
    )

    prefix, suffix = alias.rsplit("_", 1)

    assert len(alias) == 64
    assert len(prefix) == 47
    assert re.fullmatch(
        r"[0-9a-f]{16}",
        suffix,
    ) is not None


@pytest.mark.parametrize(
    ("first_identity", "second_identity"),
    (
        (
            ("first", "search"),
            ("second", "search"),
        ),
        (
            ("local", "Search"),
            ("local", "search"),
        ),
        (
            ("local", "search.docs"),
            ("local", "search-docs"),
        ),
        (
            ("a_b", "c"),
            ("a", "b_c"),
        ),
    ),
)
def test_distinct_identities_receive_distinct_aliases(
    first_identity: tuple[str, str],
    second_identity: tuple[str, str],
) -> None:
    assert create_tool_alias(
        *first_identity
    ) != create_tool_alias(
        *second_identity
    )


def test_hash_uses_characters_beyond_truncated_prefix() -> None:
    common_name = "search_" * 30

    first_alias = create_tool_alias(
        "local",
        common_name + "first",
    )
    second_alias = create_tool_alias(
        "local",
        common_name + "second",
    )

    first_prefix, first_hash = first_alias.rsplit("_", 1)
    second_prefix, second_hash = second_alias.rsplit("_", 1)

    assert first_prefix == second_prefix
    assert first_hash != second_hash


@pytest.mark.parametrize(
    ("provider_name", "tool_name"),
    (
        ("", "search"),
        ("   ", "search"),
        ("local", ""),
        ("local", "   "),
    ),
)
def test_alias_rejects_empty_identity_parts(
    provider_name: str,
    tool_name: str,
) -> None:
    with pytest.raises(
        ValueError,
        match="must not be empty",
    ):
        create_tool_alias(
            provider_name,
            tool_name,
        )