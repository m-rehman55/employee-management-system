# CLAUDE.md - Coding Assistant Workflow Notes

@AGENTS.md
@DESIGN.md

## Repository Instructions

- Shared repository instructions live in `AGENTS.md`. Keep this file limited to coding-specific workflow notes.
- For broad or uncertain changes, explore first and propose a plan before editing.
- After code edits, always run the closest verification command:
  ```bash
  .\venv\Scripts\python.exe -m pytest -v
  ```
- Keep future additions concise. If a rule applies to all agents, move it to `AGENTS.md`.

## Quality & Style Guidelines

- Never place comments on the first two lines of a source file; start with imports or declarations.
- Never use three-line header banners. Keep comments concise and readable.
- Code blocks: Use 350-character blocks only when an API signature or complex non-obvious algorithm needs explanation.
- Windows PowerShell: Use `;` to separate commands rather than `&&`.
- Always verify all 21 automated tests pass before committing or pushing changes to GitHub.
