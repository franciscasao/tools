#!/bin/bash
#
# Setup script for SQL executor
# Creates a virtual environment and installs pyodbc
#

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
VENV_DIR="$SCRIPT_DIR/venv"

echo "======================================================"
echo "SQL Executor Setup"
echo "======================================================"
echo ""

# Check if virtual environment already exists
if [ -d "$VENV_DIR" ]; then
    echo "Virtual environment already exists at: $VENV_DIR"
    read -p "Recreate it? (y/n): " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Removing existing virtual environment..."
        rm -rf "$VENV_DIR"
    else
        echo "Using existing virtual environment."
        echo ""
        echo "To activate it manually, run:"
        echo "  source venv/bin/activate"
        exit 0
    fi
fi

echo "Creating virtual environment..."
python3 -m venv "$VENV_DIR"

echo "Activating virtual environment..."
source "$VENV_DIR/bin/activate"

echo "Installing pyodbc..."
pip install --upgrade pip
pip install pyodbc

echo ""
echo "======================================================"
echo "Setup Complete!"
echo "======================================================"
echo ""
echo "To use sql_executor.py, first activate the virtual environment:"
echo ""
echo "  source venv/bin/activate"
echo ""
echo "Then run the executor:"
echo ""
echo "  python3 sql_executor.py -d cabral/ -s localhost,1433 -D YourDB -u sa -p password -v"
echo ""
echo "When done, deactivate with:"
echo ""
echo "  deactivate"
echo ""
