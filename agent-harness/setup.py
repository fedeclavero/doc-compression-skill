"""cli-anything-docpress — agent-native CLI harness for DocPress (Rust docpress-core).

Built following the HKUDS CLI-Anything HARNESS.md methodology:
PEP 420 namespace package (cli_anything/ has no __init__.py), Click CLI with
ReplSkin REPL + --json output + locked auto-save sessions + undo/redo,
wrapping the real Rust backend (`docpress-core`).
"""
from setuptools import find_namespace_packages, setup

setup(
    name="cli-anything-docpress",
    version="1.0.0",
    description="Agent-native CLI for adaptive extractive document compression with source-style PDF preservation (Rust docpress-core backend)",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    package_data={
        "cli_anything.docpress": ["skills/*.md"],
    },
    install_requires=[
        "click>=8.0.0",
        "prompt-toolkit>=3.0.0",
    ],
    entry_points={
        "console_scripts": [
            "cli-anything-docpress=cli_anything.docpress.docpress_cli:main",
        ],
    },
    python_requires=">=3.10",
)
