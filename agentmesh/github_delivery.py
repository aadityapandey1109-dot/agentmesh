"""App-owned GitHub delivery using the operator's official GitHub CLI session."""

from pathlib import Path
import json
import re
import shutil
import subprocess
from urllib.parse import urlsplit

from .security import child_environment, contains_potential_secret
from .worktrees import git


class DeliveryError(ValueError):
    def __init__(self, code, message, *, uncertain=False):
        super().__init__(message)
        self.code = code
        self.uncertain = uncertain


def github_https_repo(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() != "github.com"
        or parsed.query
        or parsed.fragment
    ):
        raise DeliveryError("invalid_remote", "Use a credential-free https://github.com/OWNER/REPO remote.")
    path = parsed.path.removesuffix("/").removesuffix(".git")
    if not re.fullmatch(r"/[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", path):
        raise DeliveryError("invalid_remote", "Use a GitHub repository URL with an owner and repository name.")
    if path.rsplit("/", 1)[1] in {".", ".."}:
        raise DeliveryError("invalid_remote", "Use a valid GitHub repository name.")
    return path[1:]


def is_github_remote(url):
    if re.match(r"(?i)^(?:[^@/]+@)?github\.com:", url):
        return True
    try:
        host = urlsplit(url).hostname
        return host is not None and host.lower().rstrip(".") == "github.com"
    except ValueError:
        return False


def safe_text(value):
    if contains_potential_secret(value):
        return "[Withheld by credential filter]"
    return value


def network_environment():
    env = {
        key: value for key, value in child_environment(allow_github_auth=True).items()
        if not key.upper().startswith(("GIT_TRACE", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))
        and key.upper() not in {
            "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG", "GIT_DIR", "GIT_WORK_TREE",
            "GIT_CURL_VERBOSE", "GIT_SSL_NO_VERIFY", "GH_DEBUG", "DEBUG", "GH_REFRESH_LOG_PATH",
        }
    }
    env.update({"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "Never", "GH_PROMPT_DISABLED": "1"})
    return env


def transport_failure(output):
    """Classify private command output without returning it to callers."""
    message = output.lower()
    if any(term in message for term in ("non-fast-forward", "protected branch", "rejected", "repository rule")):
        return DeliveryError("push_rejected", "The remote rejected the push. Inspect branch protection and remote history.")
    if any(term in message for term in ("403", "401", "authentication", "permission denied", "username",
                                        "could not read password", "repository not found", "not logged in")):
        return DeliveryError("authentication", "GitHub authentication or repository access failed. Check the GitHub CLI account and Git credential setup.")
    if any(term in message for term in ("timed out", "could not resolve", "connection", "network",
                                        "unexpected disconnect", "remote end hung up", "rpc failed")):
        return DeliveryError("network", "The remote connection was interrupted. Retry verification before preparing another push.", uncertain=True)
    return DeliveryError("remote_error", "The remote operation failed. Check the GitHub repository and branch settings.")


class GitHubDelivery:
    def _command(self, args, *, cwd=None, timeout=30):
        try:
            result = subprocess.run(
                args, cwd=cwd, env=network_environment(), stdin=subprocess.DEVNULL,
                capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise DeliveryError("network", "The remote request timed out.", uncertain=True) from exc
        except OSError as exc:
            raise DeliveryError("unavailable", "Git or GitHub CLI is unavailable.") from exc
        if result.returncode:
            raise transport_failure(result.stderr + "\n" + result.stdout)
        return result.stdout.rstrip("\r\n")

    def _api(self, endpoint):
        cli = shutil.which("gh")
        if not cli:
            raise DeliveryError("missing_cli", "Install GitHub CLI and sign in using gh auth login.")
        raw = self._command([cli, "api", "--hostname", "github.com", endpoint])
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise DeliveryError("invalid_response", "GitHub CLI returned an unexpected response.") from exc
        if not isinstance(data, dict):
            raise DeliveryError("invalid_response", "GitHub CLI returned an unexpected response.")
        return data

    def account(self):
        login = self._api("user").get("login")
        if not isinstance(login, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,79}", login):
            raise DeliveryError("invalid_response", "GitHub did not identify the signed-in account.")
        return login

    def _remote_command(self, root, *args, timeout=45):
        return self._command(
            ["git", "-C", str(root), "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
             "-c", "http.followRedirects=false", "-c", "http.sslVerify=true", "-c", "http.extraHeader=",
             "-c", "credential.helper=", "-c", "push.pushOption=",
             "-c", "credential.https://github.com.helper=!gh auth git-credential",
             *args], timeout=timeout,
        )

    def repository(self, root, remote):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}", remote):
            raise DeliveryError("invalid_remote", "Select a configured Git remote.")
        try:
            fetch = self._remote_command(root, "remote", "get-url", "--all", remote).splitlines()
            send = self._remote_command(root, "remote", "get-url", "--push", "--all", remote).splitlines()
        except DeliveryError as exc:
            raise DeliveryError("invalid_remote", "Select a configured Git remote.") from exc
        if len(fetch) != 1 or len(send) != 1:
            raise DeliveryError("invalid_remote", "GitHub delivery requires exactly one fetch URL and one push URL.")
        try:
            repo = github_https_repo(send[0])
            if github_https_repo(fetch[0]).casefold() != repo.casefold():
                raise DeliveryError("invalid_remote", "Fetch and push URLs must name the same GitHub repository.")
        except ValueError as exc:
            if isinstance(exc, DeliveryError):
                raise
            raise DeliveryError("invalid_remote", "Use a credential-free GitHub HTTPS URL.") from exc
        return repo

    def access(self, root, remote):
        repo = self.repository(root, remote)
        login = self.account()
        metadata = self._api("repos/" + repo)
        if str(metadata.get("full_name", "")).casefold() != repo.casefold():
            raise DeliveryError("invalid_remote", "GitHub reported a different repository. Update the Git remote.")
        permissions = metadata.get("permissions")
        return {
            "login": login,
            "repository": repo,
            "can_push": isinstance(permissions, dict) and permissions.get("push") is True,
            "default_branch": metadata.get("default_branch"),
        }

    def remote_tip(self, root, remote, branch):
        ref = "refs/heads/" + branch
        result = self._remote_command(root, "ls-remote", "--heads", remote, ref)
        if not result:
            return None
        sha, _, found_ref = result.partition("\t")
        if found_ref != ref or not valid_commit(sha):
            raise DeliveryError("invalid_response", "The remote returned an unexpected branch reference.")
        return sha

    def _check_candidate(self, root, remote, branch, commit, remote_tip):
        if remote_tip is None or remote_tip == commit:
            return
        self._remote_command(root, "fetch", "--no-tags", remote, "refs/heads/" + branch)
        fetched = git(root, "rev-parse", "FETCH_HEAD")
        if remote_tip != fetched:
            raise DeliveryError("remote_changed", "The remote branch changed during verification. Prepare delivery again.")
        result = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", remote_tip, commit],
                                capture_output=True, env=network_environment(), timeout=15)
        if result.returncode != 0:
            raise DeliveryError("non_fast_forward", "The remote contains commits absent locally. Review before pushing.")

    def _scan_outgoing(self, root, commit, base):
        revisions = [base + ".." + commit] if base else [commit]
        count = int(git(root, "rev-list", "--count", *revisions))
        if count > 100:
            raise DeliveryError("review_limit", "The outgoing history exceeds 100 commits. Use a smaller delivery branch.")
        if not count:
            return
        names = git(root, "log", "--format=", "--name-only", "-z", *revisions)
        if contains_potential_secret(json.dumps([name.lstrip("\n") for name in names.split("\x00")])):
            raise DeliveryError("credential_filter", "The outgoing history contains a sensitive file path.")
        messages = git(root, "log", "--format=%B", *revisions)
        if contains_potential_secret(messages):
            raise DeliveryError("credential_filter", "An outgoing commit message matches the credential filter.")
        changes = git(root, "log", "--format=", "--no-ext-diff", "--no-textconv",
                      "--patch", "--full-history", "--diff-merges=first-parent", *revisions)
        if len(changes.encode("utf-8")) > 4_000_000:
            raise DeliveryError("review_limit", "The outgoing text exceeds the review limit. Use a smaller delivery branch.")
        for line in changes.splitlines():
            if line.startswith("+") and not line.startswith("+++") and contains_potential_secret(line[1:]):
                raise DeliveryError("credential_filter", "Outgoing changes match the credential filter.")

    def prepare(self, root, remote):
        root = Path(root).resolve()
        access = self.access(root, remote)
        if not access["can_push"]:
            raise DeliveryError("permission", "The signed-in GitHub account has no repository push permission.")
        branch = current_branch(root)
        commit = git(root, "rev-parse", "HEAD")
        remote_tip = self.remote_tip(root, remote, branch)
        self._check_candidate(root, remote, branch, commit, remote_tip)
        scan_base = remote_tip
        if scan_base is None and access["default_branch"] and access["default_branch"] != branch:
            default = access["default_branch"]
            default_tip = self.remote_tip(root, remote, default)
            if default_tip:
                self._remote_command(root, "fetch", "--no-tags", remote, "refs/heads/" + default)
                if git(root, "rev-parse", "FETCH_HEAD") != default_tip:
                    raise DeliveryError("remote_changed", "The default branch changed. Prepare delivery again.")
                scan_base = default_tip
        self._scan_outgoing(root, commit, scan_base)
        # This checks the actual Git credential helper before issuing a plan.
        if remote_tip != commit:
            self._push(root, remote, branch, commit, dry_run=True)
        changed = git(root, "show", "--format=", "--stat", commit)
        return {**access, "remote": remote, "branch": branch, "commit": commit, "remote_tip": remote_tip,
                "subject": safe_text(git(root, "show", "-s", "--format=%s", commit)),
                "changed": safe_text(changed)[:8000]}

    def publish(self, root, plan):
        root = Path(root).resolve()
        remote, branch, commit = (plan[key] for key in ("remote", "branch", "commit"))
        if current_branch(root) != branch or git(root, "rev-parse", "HEAD") != commit:
            raise DeliveryError("local_changed", "The local branch or commit changed. Review a new plan.")
        if self.repository(root, remote).casefold() != plan["repository"].casefold():
            raise DeliveryError("remote_changed", "The GitHub repository changed. Review a new plan.")
        if self.account().casefold() != plan["login"].casefold():
            raise DeliveryError("account_changed", "The active GitHub account changed. Review a new plan.")
        before = self.remote_tip(root, remote, branch)
        if before == commit:
            return {"commit": commit, "already_present": True}
        if before != plan["remote_tip"]:
            raise DeliveryError("remote_changed", "The GitHub branch changed. Review a new plan.")
        try:
            self._push(root, remote, branch, commit)
        except DeliveryError as exc:
            if not exc.uncertain:
                raise
            # A lost response can occur after GitHub accepted the update.
            try:
                if self.remote_tip(root, remote, branch) == commit:
                    return {"commit": commit, "already_present": False}
            except DeliveryError:
                pass
            raise exc
        try:
            after = self.remote_tip(root, remote, branch)
        except DeliveryError as exc:
            raise DeliveryError("verification_pending", "Git reported a push. Remote verification is pending; retry the same plan.", uncertain=True) from exc
        if after != commit:
            raise DeliveryError("verification_pending", "The approved commit was not observed on GitHub. Retry verification.", uncertain=True)
        return {"commit": commit, "already_present": False}

    def _push(self, root, remote, branch, commit, *, dry_run=False):
        options = ["--porcelain", "--no-verify", "--no-follow-tags", "--recurse-submodules=no"]
        if dry_run:
            options.append("--dry-run")
        self._remote_command(root, "push", *options, remote, f"{commit}:refs/heads/{branch}",
                             timeout=45 if dry_run else 90)


def valid_commit(commit):
    return bool(re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit))


def current_branch(root):
    branch = git(root, "branch", "--show-current")
    if not branch:
        raise DeliveryError("detached_head", "Switch to a local delivery branch first.")
    return branch
