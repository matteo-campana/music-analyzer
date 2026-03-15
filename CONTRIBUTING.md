# Contributing

Thank you for contributing to Music Organizer Application.

## Setup

1. Fork the repository and create a feature branch.
2. Install dependencies:
   - `pip install -e .[dev]`
   - Optional desktop dependencies: `pip install -e .[desktop]`
3. Run tests before opening a pull request:
   - `python -m pytest -q`

## Coding Rules

- Follow SOLID principles and keep business logic in `core/`.
- Keep `cli/` and `desktop/` as presentation layers only.
- Use Python 3.11+ typing (`list[str]`, `str | None`).
- Use `pathlib.Path` for filesystem paths.
- For file operations, preserve dry-run and undo behavior.

## Pull Request Checklist

- [ ] Tests pass locally.
- [ ] New behavior includes tests (happy path + edge case).
- [ ] README/config/docs updated if behavior changed.
- [ ] No unrelated refactors included.

## Reporting Issues

Please use GitHub Issues with clear reproduction steps and expected behavior.
