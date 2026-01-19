#!/usr/bin/env python3
"""
SQL File Splitter - Split large SQL Server export files into smaller chunks.

This tool splits large SQL Server 2008 R2 export files into smaller chunks
suitable for upload to CloudBeaver or other platforms, while preserving
complete SQL statements and respecting GO batch boundaries.
"""

import argparse
import sys
from pathlib import Path
from file_processor import split_sql_file, format_size


def main():
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        description='Split large SQL Server export files into smaller chunks',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s database_export.sql
  %(prog)s database_export.sql -s 10M -o ./split_files/
  %(prog)s database_export.sql --strip-go  # For CloudBeaver (removes GO statements)
  %(prog)s database_export.sql --dry-run
  %(prog)s database_export.sql -s 5MB --encoding latin-1

Note: Input encoding is auto-detected. Output files are UTF-8 by default.
      Use --strip-go when uploading to CloudBeaver (GO statements cause errors).

Size format: Use K, M, or G suffix (e.g., 10M, 5MB, 1G, 500K)
        """
    )

    parser.add_argument(
        'input_file',
        help='Input SQL file to split'
    )

    parser.add_argument(
        '-s', '--max-size',
        default='10M',
        help='Maximum size per output file (default: 10M)'
    )

    parser.add_argument(
        '-o', '--output-dir',
        help='Output directory (default: same as input file)'
    )

    parser.add_argument(
        '--encoding',
        default=None,
        help='Input file encoding (default: auto-detect). Override with utf-8, utf-16, latin-1, etc.'
    )

    parser.add_argument(
        '--output-encoding',
        default='utf-8',
        help='Output file encoding (default: utf-8)'
    )

    parser.add_argument(
        '--strip-go',
        action='store_true',
        help='Remove GO statements from output files (required for CloudBeaver)'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Preview without creating files'
    )

    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Show detailed progress'
    )

    args = parser.parse_args()

    # Validate input file
    input_path = Path(args.input_file)
    if not input_path.exists():
        print(f"Error: Input file not found: {args.input_file}", file=sys.stderr)
        sys.exit(1)

    # Print header
    print("=" * 50)
    print("SQL File Splitter")
    print("=" * 50)
    print()

    try:
        # Run the splitter
        stats = split_sql_file(
            input_file=args.input_file,
            max_size=args.max_size,
            output_dir=args.output_dir,
            encoding=args.encoding,
            output_encoding=args.output_encoding,
            strip_go=args.strip_go,
            dry_run=args.dry_run,
            verbose=args.verbose
        )

        # Print results
        print()
        print("=" * 50)
        print("Completed!")
        print("=" * 50)
        print(f"Created files: {stats['file_count']}")
        print(f"Total batches: {stats['total_batches']}")
        if stats['file_count'] > 0:
            print(f"Average size: {format_size(stats['average_size'])}")

        # Print warnings if any
        if stats['warnings']:
            print()
            print("Warnings:")
            for warning in stats['warnings']:
                print(f"  - {warning}")

        if stats['oversized_batches']:
            print()
            print(f"Note: {len(stats['oversized_batches'])} batch(es) exceeded max size")
            print("(These were written as-is to preserve statement integrity)")

        if not args.dry_run:
            print()
            print(f"Output directory: {stats['output_dir']}")
            print("Files are ready for CloudBeaver upload!")

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except IOError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except UnicodeDecodeError as e:
        print(f"Error: Encoding issue - {e}", file=sys.stderr)
        print(f"Try specifying a different encoding with --encoding", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
