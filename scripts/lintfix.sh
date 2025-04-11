#!/bin/bash
# Auto-format and fix Python code

# Run black formatter
black .

# Run ruff with auto-fix
ruff check --fix .