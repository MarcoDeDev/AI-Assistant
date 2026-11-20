import hashlib
import json
import re


_MAX_ALIAS_LENGTH = 64
_HASH_SUFFIX_LENGTH = 16
_MAX_PREFIX_LENGTH = (
    _MAX_ALIAS_LENGTH
    - _HASH_SUFFIX_LENGTH
    - 1
)


def create_tool_alias(
    provider_name: str,
    tool_name: str,
) -> str:
    if not provider_name.strip():
        raise ValueError(
            "Tool provider name must not be empty."
        )

    if not tool_name.strip():
        raise ValueError(
            "Tool name must not be empty."
        )

    identity = json.dumps(
        [provider_name, tool_name],
        ensure_ascii=True,
        separators=(",", ":"),
    )

    digest = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()[:_HASH_SUFFIX_LENGTH]

    readable_prefix = re.sub(
        r"[^a-z0-9_]+",
        "_",
        f"t_{provider_name}_{tool_name}".lower(),
    )

    readable_prefix = readable_prefix[
        :_MAX_PREFIX_LENGTH
    ].rstrip("_")

    return f"{readable_prefix}_{digest}"