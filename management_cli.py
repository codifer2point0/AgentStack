from __future__ import annotations

"""Repo-root CLI entrypoint for the management + specialty agents system.

This avoids Python package import issues when running `python management_cli.py`.
"""

from agents.management_cli import main


if __name__ == "__main__":
    main()
