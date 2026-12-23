# Dependency audit

## Implemented package declarations

The project declares Python `>=3.11`, FastAPI `>=0.115,<1`, uvicorn `>=0.30,<1`, Pydantic `>=2.10,<3`, pytest `>=8,<10`, and httpx `>=0.28,<1` for optional tests. Runtime versions are ranges and must be locked before a reproducible release.

The scheduler and Git worktree smoke tests use only Python's standard library and the installed `git` executable.

## Environment evidence

At audit time the available Python is 3.14. The environment did not have FastAPI, httpx, uvicorn or pytest installed. No package installation was attempted because network access failed during GitHub clone (`Could not resolve host: github.com`). Dependency vulnerability scanning has not been performed.

## Next checks

- Pin compatible dependency ranges in a lock file after install testing on supported Python versions.
- Run `pip check` and a dependency vulnerability audit in a network-enabled environment.
- Review transitive dependency advisories before publishing a release.

