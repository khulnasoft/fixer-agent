# -*- coding: utf-8 -*-
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
import difflib
from typing import List, Dict, Optional, Tuple, Any

PROJECT_ROOT = Path(__file__).parent

# Add command line argument parsing
parser = argparse.ArgumentParser()
parser.add_argument("--file", default="main.py", help="Target file to fix")
parser.add_argument("--preview", action="store_true", help="Preview changes before applying")
parser.add_argument("--apply", action="store_true", help="Apply fixes to the file")
args = parser.parse_args()

TARGET_FILE = args.file


def check_pyright_installed() -> bool:
    """Check if Pyright is installed and available."""
    if shutil.which("pyright") is None:
        print(
            "❌ Pyright is not installed. Please install it with 'npm install -g pyright'"
        )
        return False
    return True


def run_pyright(file_path: str) -> Optional[List[Dict[str, Any]]]:
    """Run Pyright on the given file and return diagnostics."""
    print(f"🔍 Running Pyright on {file_path}...")

    if not check_pyright_installed():
        return None

    try:
        result = subprocess.run(
            ["pyright", file_path, "--outputjson"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )

        if not result.stdout.strip():
            if result.stderr:
                print(f"❌ Pyright error: {result.stderr.strip()}")
            else:
                print("❌ Pyright returned empty output")
            return None

        try:
            parsed_json = json.loads(result.stdout)
            # Wrap the result with source information
            return [{"source": "pyright", "data": parsed_json}]
        except json.JSONDecodeError as e:
            print(f"❌ Failed to parse Pyright output: {e}")
            print(f"Output starts with: {result.stdout[:100]}...")
            return None

    except FileNotFoundError:
        print(
            "❌ Pyright executable not found. Make sure it's installed and in your PATH."
        )
        return None
    except Exception as e:
        print(f"❌ Failed to run Pyright: {e}")
        if "result" in locals() and result.stderr:
            print(f"Error details: {result.stderr}")
        return None


def parse_diagnostics(diagnostics: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Parse diagnostics from Pyright output."""
    if diagnostics is None:
        # If diagnostics is None, there was an error running Pyright
        return []

    # Print available keys for debugging
    # print(f"Available keys in diagnostics: {diagnostics.keys()}")

    if "diagnostics" in diagnostics:
        # New Pyright format may use "diagnostics" directly
        problems = diagnostics["diagnostics"]
        if not problems:
            print("✅ No issues found!")
            return []
        print(f"🚨 Found {len(problems)} issue(s):")
        return problems
    elif "generalDiagnostics" in diagnostics:
        # Older format with generalDiagnostics

        problems = diagnostics["generalDiagnostics"]
        if not problems:
            print("✅ No issues found!")
            return []

        print(f"🚨 Found {len(problems)} issue(s):")
        return problems
    else:
        print("✅ No diagnostic data found in output.")
        return []


def simulate_ai_fix(problem: Dict[str, Any], code_lines: List[str]) -> Tuple[int, str]:
    """Simulate an AI fix for a given problem."""
    line_num = problem["range"]["start"]["line"]
    original_line = code_lines[line_num]
    msg = problem["message"]

    print(f"\n🧠 AI Suggestion for line {line_num + 1}:")
    print(f"🔸 {msg}")
    print(f"🔎 Original: {original_line.strip()}")

    # Clean the line for comparison purposes
    clean_line = original_line.strip()

    # Check if line already has comments to avoid duplicates
    has_comment = any(
        marker in original_line
        for marker in ["# FIXME", "# TODO", "# type:", "# type: ignore"]
    )

    # Check if function already has type annotations
    has_param_annotation = (
        "): " in original_line or "): " in original_line or ": Any" in original_line
    )
    has_return_annotation = " -> " in original_line

    # Helper function to extract variable or object name from attribute access
    def get_object_name(line):
        # For attribute access like y.lower()
        if "." in line:
            # Look for specific patterns in the line
            if "print(" in line:
                # For print statements like print(y.lower())
                content = line.split("print(")[1].split(")")[0]
                if "." in content:
                    return content.split(".")[0].strip()
            else:
                # General case
                parts = line.strip().split(".")
                if parts and parts[0]:
                    return parts[0].strip()
        return None

    # Helper to extract parameter name
    def extract_param_name(msg):
        if "parameter" in msg and '"' in msg:
            # Extract parameter name from message like: Type of parameter "x" is unknown
            parts = msg.split('"')
            if len(parts) >= 2:
                return parts[1]  # Return the parameter name between quotes
        return None

    # Define fixes as pairs of (trigger phrase, fix function)
    # Organized by categories, ordered to avoid conflicts
    fixes = [
        # None-related fixes
        (
            "Cannot access attribute",
            lambda line: (
                f"if {get_object_name(line)} is not None:\n    {line}"
                if get_object_name(line)
                else line.rstrip() + "  # FIXME: Check for None"
            ),
        ),
        (
            "possibly 'None'",
            lambda line: (
                f"if {line.strip().split('=')[0].strip()} is not None:\n    {line}"
                if "=" in line
                else line + "  # FIXME: Check for None"
            ),
        ),
        (
            "cannot be None",
            lambda line: (
                f"if {line.strip().split('=')[0].strip()} is not None:\n    {line}"
                if "=" in line
                else line + "  # FIXME: Check for None"
            ),
        ),
        # Function definition fixes
        (
            "Return type is unknown",
            lambda line: (
                line.replace("):", ") -> Any:")
                if "):" in line and "def " in line and not has_return_annotation
                else line
            ),
        ),
        (
            "missing return type",
            lambda line: (
                line.replace("):", ") -> Any:")
                if "):" in line and "def " in line and not has_return_annotation
                else line
            ),
        ),
        # Parameter type fixes
        (
            "Type of parameter",
            lambda line: (
                line
                if has_param_annotation
                else (
                    line.replace(
                        f"({extract_param_name(msg)}",
                        f"({extract_param_name(msg)}: Any",
                    )
                    if "def " in line and extract_param_name(msg)
                    else (
                        line.replace("()", "(x: Any)")
                        if "def " in line and "()" in line
                        else (
                            line.replace(")", ": Any)")
                            if "def " in line and ")" in line
                            else line
                        )
                    )
                )
            ),
        ),
        (
            "parameter missing",
            lambda line: (
                line
                if has_param_annotation
                else (
                    line.replace(")", ": Any)")
                    if "def " in line and ")" in line
                    else line
                )
            ),
        ),
        (
            "Type annotation is missing for parameter",
            lambda line: (
                line
                if has_param_annotation
                else (
                    line.replace(
                        f"({extract_param_name(msg)}",
                        f"({extract_param_name(msg)}: Any",
                    )
                    if "def " in line and extract_param_name(msg)
                    else line
                )
            ),
        ),
        # Type annotation for variables
        (
            "missing type annotation",
            lambda line: (
                line.rstrip() + "  # type: Any"
                if "=" in line and "def " not in line
                else line
            ),
        ),
        # Import-related fixes
        (
            "cannot be imported",
            lambda line: line.replace("import ", "# FIXME: Check import - import "),
        ),
        ("No module named", lambda line: "# TODO: Install missing package\n" + line),
        ("module not found", lambda line: "# TODO: Install missing package\n" + line),
        # Variable declaration
        ("undefined variable", lambda line: f"# TODO: Define variable first\n{line}"),
        ("not defined", lambda line: f"# TODO: Define variable first\n{line}"),
        ("possibly unbound", lambda line: f"# Initialize variable before use\n{line}"),
        # Type compatibility
        (
            "incompatible type",
            lambda line: line.rstrip() + "  # type: ignore # Fix type",
        ),
        (
            "incompatible types",
            lambda line: line.rstrip() + "  # type: ignore # Fix type",
        ),
        (
            "Type of expression is unknown",
            lambda line: (
                line.rstrip() + "  # type: Any" if "return " not in line else line
            ),
        ),
        (
            "type of expression is unknown",
            lambda line: (
                line.rstrip() + "  # type: Any" if "return " not in line else line
            ),
        ),
        # Unused vars/imports
        (
            "unused variable",
            lambda line: (
                line.replace(
                    line.strip().split("=")[0].strip(),
                    f"_{line.strip().split('=')[0].strip()}",
                )
                if "=" in line
                else line
            ),
        ),
        ("imported but unused", lambda line: "# " + line.strip()),
    ]

    # Try each fix in order
    if has_comment:
        # If line already has a comment, don't add another one
        new_line = original_line
    else:
        # Initialize new_line to original in case no fix is applied
        new_line = original_line

        # Try to apply fixes
        for trigger, fixer in fixes:
            if trigger in msg:
                fixed_line = fixer(original_line)
                # Only accept the fix if it actually changed something
                if fixed_line.strip() != clean_line:
                    new_line = fixed_line
                    break

        # Apply default fix only if no specific fix was applied and line isn't already fixed
        if new_line.strip() == clean_line:
            # Default case if no matches found
            new_line = original_line.rstrip() + "  # FIXME: Check this line"
            new_line = original_line + "  # FIXME: Check this line"

    print(f"🛠️  Simulated Fix: {new_line.strip()}")
    return line_num, new_line


def apply_fixes(file_path: str, problems: List[Dict[str, Any]]) -> None:
    """Apply fixes to the file based on the problems."""
    # Create a backup before making changes
    backup_path = file_path + ".bak"
    shutil.copyfile(file_path, backup_path)
    print(f"🧾 Backup created at {backup_path}")

    with open(file_path, "r") as f:
        lines = f.readlines()

    updated = False
    for problem in problems:
        line_num, fixed_line = simulate_ai_fix(problem, lines)
        # Only update if the fix actually changed something
        if fixed_line.strip() != lines[line_num].strip():
            # Make sure the line ends with a single newline
            if not fixed_line.endswith("\n"):
                fixed_line = fixed_line.rstrip() + "\n"
            lines[line_num] = fixed_line
            updated = True
    if updated:
        with open(file_path, "w") as f:
            f.writelines(lines)
        print("✅ Applied simulated AI fixes to", file_path)
    else:
        print("✅ No changes made.")


def preview_changes(original_lines: List[str], updated_lines: List[str]) -> None:
    diff = difflib.unified_diff(
        original_lines, updated_lines, lineterm="", fromfile="Original", tofile="Updated"
    )
    print("\n".join(diff))


def run_fixer():
    full_path = str(PROJECT_ROOT / TARGET_FILE)
    file_path = Path(full_path)

    # Check if the file exists before running Pyright
    if not file_path.exists():
        print(f"❌ Error: File not found: {full_path}")
        print(
            "Please make sure the file exists or specify a different file with --file"
        )
        sys.exit(1)

    diagnostics = run_pyright(full_path)

    if diagnostics is None:
        # Exit with error if Pyright failed
        sys.exit(1)

    problems = parse_diagnostics(diagnostics)

    if problems:
        apply_fixes(full_path, problems)


if __name__ == "__main__":
    if "--test" in sys.argv:
        # Test fix simulation with mock diagnostic
        test_line = "value = get_data()"
        test_problem = {
            "range": {"start": {"line": 0}},
            "message": "value is possibly 'None'",
        }
        print("🔍 Running test for simulate_ai_fix()...")
        print("Input line:", test_line)
        print("Diagnostic message:", test_problem["message"])
        fixed_line = simulate_ai_fix(test_problem, [test_line])
        print("Output:", fixed_line)
    else:
        print("🤖 Fixer Agent v0.2 – AI Mode Simulated")
        run_fixer()
