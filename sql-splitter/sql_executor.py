#!/usr/bin/env python3
"""
SQL Executor - Execute split SQL files sequentially against a database.

Automatically runs all split SQL files in order, bypassing browser memory limitations.
"""

import argparse
import glob
import sys
import time
from pathlib import Path


def execute_files_with_pyodbc(files, server, database, username=None, password=None,
                                trusted=False, verbose=False):
    """
    Execute SQL files using pyodbc (SQL Server).

    Args:
        files: List of SQL file paths
        server: SQL Server hostname/IP
        database: Database name
        username: Username (if not using trusted connection)
        password: Password (if not using trusted connection)
        trusted: Use Windows Authentication
        verbose: Show detailed output
    """
    try:
        import pyodbc
    except ImportError:
        print("Error: pyodbc not installed. Install with: pip install pyodbc")
        sys.exit(1)

    # Build connection string
    if trusted:
        conn_str = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};Trusted_Connection=yes"
    else:
        conn_str = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};UID={username};PWD={password}"

    try:
        if verbose:
            print(f"Connecting to {server}/{database}...")

        conn = pyodbc.connect(conn_str, autocommit=True)
        cursor = conn.cursor()

        if verbose:
            print("Connected successfully!")
            print()

        success_count = 0
        failed_count = 0

        for i, file_path in enumerate(files, 1):
            file_path = Path(file_path)

            print(f"[{i}/{len(files)}] Executing: {file_path.name}...", end=" ", flush=True)

            try:
                start_time = time.time()

                # Read file
                with open(file_path, 'r', encoding='utf-8') as f:
                    sql = f.read()

                # Skip empty files or files with only comments
                sql_stripped = sql.strip()
                if not sql_stripped or sql_stripped.startswith('--'):
                    print("SKIPPED (empty)")
                    continue

                # Execute SQL
                # Note: SQL Server requires splitting by GO, but we've already stripped GO
                # So we can execute the whole file as one batch
                cursor.execute(sql)

                elapsed = time.time() - start_time
                print(f"SUCCESS ({elapsed:.1f}s)")
                success_count += 1

            except Exception as e:
                print(f"FAILED")
                if verbose:
                    print(f"  Error: {e}")
                failed_count += 1

                # Ask user if they want to continue
                if failed_count > 0:
                    response = input("  Continue with remaining files? (y/n): ")
                    if response.lower() != 'y':
                        break

        cursor.close()
        conn.close()

        print()
        print("=" * 50)
        print("Execution Summary")
        print("=" * 50)
        print(f"Total files: {len(files)}")
        print(f"Succeeded: {success_count}")
        print(f"Failed: {failed_count}")

        return failed_count == 0

    except Exception as e:
        print(f"Connection error: {e}")
        sys.exit(1)


def get_sql_files(directory):
    """
    Get list of SQL files in order.

    Args:
        directory: Directory containing split SQL files

    Returns:
        list: Sorted list of SQL file paths
    """
    pattern = str(Path(directory) / "*.sql")
    files = sorted(glob.glob(pattern))

    if not files:
        print(f"Error: No SQL files found in {directory}")
        sys.exit(1)

    return files


def main():
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        description='Execute split SQL files sequentially against SQL Server',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Using Windows Authentication
  %(prog)s -d ./split_files/ -s localhost -D mydb --trusted

  # Using SQL Authentication
  %(prog)s -d ./split_files/ -s localhost -D mydb -u sa -p password

  # Verbose output
  %(prog)s -d ./split_files/ -s localhost -D mydb --trusted -v

Note: Requires pyodbc and ODBC Driver 17 for SQL Server
      Install: pip install pyodbc
        """
    )

    parser.add_argument(
        '-d', '--directory',
        required=True,
        help='Directory containing split SQL files'
    )

    parser.add_argument(
        '-s', '--server',
        required=True,
        help='SQL Server hostname or IP address'
    )

    parser.add_argument(
        '-D', '--database',
        required=True,
        help='Database name'
    )

    parser.add_argument(
        '-u', '--username',
        help='Username (for SQL Authentication)'
    )

    parser.add_argument(
        '-p', '--password',
        help='Password (for SQL Authentication)'
    )

    parser.add_argument(
        '--trusted',
        action='store_true',
        help='Use Windows Authentication (ignores username/password)'
    )

    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Show detailed progress and errors'
    )

    args = parser.parse_args()

    # Validate authentication
    if not args.trusted and (not args.username or not args.password):
        print("Error: Must provide either --trusted or both -u/--username and -p/--password")
        sys.exit(1)

    # Get SQL files
    files = get_sql_files(args.directory)

    print("=" * 50)
    print("SQL File Executor")
    print("=" * 50)
    print(f"Directory: {args.directory}")
    print(f"Server: {args.server}")
    print(f"Database: {args.database}")
    print(f"Files found: {len(files)}")
    print()

    # Confirm execution
    response = input("Execute all files? (y/n): ")
    if response.lower() != 'y':
        print("Cancelled.")
        sys.exit(0)

    print()

    # Execute files
    success = execute_files_with_pyodbc(
        files=files,
        server=args.server,
        database=args.database,
        username=args.username,
        password=args.password,
        trusted=args.trusted,
        verbose=args.verbose
    )

    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
