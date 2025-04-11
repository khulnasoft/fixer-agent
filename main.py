[tool.pyright]
typeCheckingMode = "strict"
useLibraryCodeForTypes = true
reportMissingTypeStubs = "warning"
reportMissingParameterType = "error"
reportMissingReturnType = "error"
reportUnusedVariable = "warning"
reportGeneralTypeIssues = "error"
reportOptionalMemberAccess = "warning"
reportOptionalSubscript = "error"
reportUndefinedVariable = "error"

pythonVersion = "3.9"
# pythonPlatform = "All"  # This line is redundant unless you need specific platform targeting

# Directories to exclude from type checking
exclude = [
    "**/node_modules",
    "**/__pycache__",
    "**/.*"
]

# Files to include for type checking
include = [
    "main.py",
    "fixer_agent.py"
]

[tool.poetry.group.dev.dependencies]
pyright = "^1.1.399"

[project]
name = "fixer-agent"
version = "0.1.0"
description = "AI-powered code fixer using pyright and GPT"
authors = [
    {name = "KhulnaSoft Developer Team"}
]
license = {text = "MIT"}
readme = "README.md"
requires-python = ">=3.7,<4.0"  # Support Python >= 3.7 but less than 4.0
dependencies = [
    "click (>=8.1.8,<9.0.0)"
]

[build-system]
requires = ["poetry-core>=2.0.0,<3.0.0"]
build-backend = "poetry.core.masonry.api"
