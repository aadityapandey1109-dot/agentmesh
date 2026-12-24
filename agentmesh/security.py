"""Conservative checkpoint guards for common credential formats and sensitive files."""
import re
import os

_PATTERNS=(
    re.compile(r"(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)\b\s*[:=]\s*[\"']?[A-Za-z0-9_./+=-]{12,}"),
    re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{30,}|xox[baprs]-[A-Za-z0-9-]{15,}|AKIA[0-9A-Z]{16})\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
_SENSITIVE_PATH=re.compile(r"(?i)(?:^|[\"/])(?:\.env(?:\.[^\"/]*)?|\.npmrc|\.pypirc|id_rsa|id_ed25519|credentials(?:\.json)?|secrets?\.ya?ml)(?:[\"/]|$)")

def contains_potential_secret(text: str) -> bool:
    return bool(_SENSITIVE_PATH.search(text) or any(pattern.search(text) for pattern in _PATTERNS))


_GITHUB_AUTH = {"GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"}


def child_environment(env=None, *, allow_github_auth=False):
    """Pass the coordinator's GitHub credentials only to its delivery transport."""
    excluded = {"AGENTMESH_TOKEN"} if allow_github_auth else {"AGENTMESH_TOKEN"} | _GITHUB_AUTH
    return {
        key: value
        for key, value in (os.environ if env is None else env).items()
        if key.upper() not in excluded
    }

