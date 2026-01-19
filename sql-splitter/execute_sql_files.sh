#!/bin/bash
#
# Execute SQL files sequentially using sqlcmd
#
# Usage:
#   ./execute_sql_files.sh <directory> <server> <database> [options]
#
# Examples:
#   # Windows Authentication
#   ./execute_sql_files.sh ./split_files/ localhost mydb -E
#
#   # SQL Authentication
#   ./execute_sql_files.sh ./split_files/ localhost mydb -U sa -P password
#

set -e

# Check arguments
if [ "$#" -lt 3 ]; then
    echo "Usage: $0 <directory> <server> <database> [sqlcmd options]"
    echo ""
    echo "Examples:"
    echo "  $0 ./split_files/ localhost mydb -E"
    echo "  $0 ./split_files/ localhost mydb -U sa -P password"
    exit 1
fi

DIRECTORY="$1"
SERVER="$2"
DATABASE="$3"
shift 3
SQLCMD_OPTIONS="$@"

# Check if sqlcmd is installed
if ! command -v sqlcmd &> /dev/null; then
    echo "Error: sqlcmd not found. Install SQL Server command-line tools."
    exit 1
fi

# Check if directory exists
if [ ! -d "$DIRECTORY" ]; then
    echo "Error: Directory not found: $DIRECTORY"
    exit 1
fi

# Get SQL files
FILES=($(ls -1 "$DIRECTORY"/*.sql 2>/dev/null | sort))

if [ ${#FILES[@]} -eq 0 ]; then
    echo "Error: No SQL files found in $DIRECTORY"
    exit 1
fi

echo "======================================================"
echo "SQL File Executor (sqlcmd)"
echo "======================================================"
echo "Directory: $DIRECTORY"
echo "Server: $SERVER"
echo "Database: $DATABASE"
echo "Files found: ${#FILES[@]}"
echo ""

# Confirm execution
read -p "Execute all files? (y/n): " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Cancelled."
    exit 0
fi

echo ""

SUCCESS_COUNT=0
FAILED_COUNT=0

# Execute each file
for i in "${!FILES[@]}"; do
    FILE="${FILES[$i]}"
    FILENAME=$(basename "$FILE")
    FILE_NUM=$((i + 1))

    echo -n "[$FILE_NUM/${#FILES[@]}] Executing: $FILENAME... "

    START_TIME=$(date +%s)

    # Execute with sqlcmd
    if sqlcmd -S "$SERVER" -d "$DATABASE" $SQLCMD_OPTIONS -i "$FILE" -b > /dev/null 2>&1; then
        END_TIME=$(date +%s)
        ELAPSED=$((END_TIME - START_TIME))
        echo "SUCCESS (${ELAPSED}s)"
        ((SUCCESS_COUNT++))
    else
        echo "FAILED"
        ((FAILED_COUNT++))

        # Ask to continue
        if [ $FAILED_COUNT -gt 0 ]; then
            read -p "  Continue with remaining files? (y/n): " -n 1 -r
            echo ""
            if [[ ! $REPLY =~ ^[Yy]$ ]]; then
                break
            fi
        fi
    fi
done

echo ""
echo "======================================================"
echo "Execution Summary"
echo "======================================================"
echo "Total files: ${#FILES[@]}"
echo "Succeeded: $SUCCESS_COUNT"
echo "Failed: $FAILED_COUNT"

if [ $FAILED_COUNT -eq 0 ]; then
    exit 0
else
    exit 1
fi
