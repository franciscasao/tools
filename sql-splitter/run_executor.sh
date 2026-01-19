#!/bin/bash
#
# Wrapper script to run sql_executor.py with automatic venv activation
#

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
VENV_DIR="$SCRIPT_DIR/venv"
VENV_PYTHON="$VENV_DIR/bin/python3"

# Check if virtual environment exists
if [ ! -d "$VENV_DIR" ]; then
    echo "Error: Virtual environment not found."
    echo "Please run: ./setup_executor.sh"
    exit 1
fi

# Check if venv python exists
if [ ! -f "$VENV_PYTHON" ]; then
    echo "Error: Virtual environment Python not found."
    echo "Please run: ./setup_executor.sh"
    exit 1
fi

# Run sql_executor.py with the venv's Python directly
"$VENV_PYTHON" "$SCRIPT_DIR/sql_executor.py" "$@"
