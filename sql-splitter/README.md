# SQL File Splitter

A Python-based CLI tool to split large SQL Server 2008 R2 export files into smaller chunks suitable for CloudBeaver upload, while preserving complete SQL statements and respecting GO batch boundaries.

## Features

- **Automatic Encoding Detection & Conversion**: Detects UTF-16, UTF-8, Latin-1 automatically via BOM and heuristics. Output files are UTF-8 by default (converts UTF-16 → UTF-8 automatically)
- **Memory Efficient**: Streams files line-by-line, handles 1GB+ files without loading entire file into memory
- **Statement Integrity**: Preserves complete SQL statements, never splits at GO boundaries
- **Context-Aware Parsing**: Correctly identifies GO statements while accounting for:
  - String literals: `INSERT INTO t VALUES ('GO')`
  - Comments: `-- GO` or `/* GO */`
  - Quoted identifiers: `SELECT * FROM [GO]`
- **Configurable Chunk Size**: Default 10MB, customizable via command line
- **Dry Run Mode**: Preview split operation without creating files
- **Detailed Statistics**: Reports file count, batch count, warnings

## Requirements

- Python 3.6 or higher
- No external dependencies (uses Python standard library only)

## Installation

No installation required. Simply clone or download the scripts:

```bash
cd /Users/franciscasao/Developer/scripts/
```

Ensure the main script is executable:

```bash
chmod +x sql_splitter.py sql_executor.py execute_sql_files.sh
```

## Quick Start

Complete workflow from splitting to execution:

```bash
# One-time setup: Install dependencies
./setup_executor.sh

# Step 1: Split large SQL file (auto-detects UTF-16, converts to UTF-8, removes GO)
python3 sql_splitter.py ~/Downloads/large_export.sql --strip-go -o ./output/ -v

# Step 2: Execute all split files automatically (bypasses CloudBeaver browser)
# Option A: Python script (recommended) - for SQL Server in Docker
./run_executor.sh -d ./output/ -s localhost,1433 -D your-database -u sa -p password -v

# Option B: Shell script (requires sqlcmd)
./execute_sql_files.sh ./output/ localhost,1433 your-database -U sa -P password
```

That's it! No manual file uploads, no browser crashes.

## Usage

### Basic Usage

Split a SQL file with default settings (10MB chunks):

```bash
python sql_splitter.py database_export.sql
```

### Advanced Options

```bash
python sql_splitter.py <input_file> [options]

Options:
  -s, --max-size SIZE      Maximum size per file (default: 10M)
                           Supports K, M, G suffixes (e.g., 5M, 500K, 1G)

  -o, --output-dir DIR     Output directory (default: same as input file)

  --encoding ENCODING      Input file encoding (default: auto-detect)
                           Override with utf-8, utf-16, latin-1, cp1252, etc.

  --output-encoding ENC    Output file encoding (default: utf-8)

  --strip-go               Remove GO statements from output (required for CloudBeaver)

  --dry-run                Preview split without creating files

  -v, --verbose            Show detailed progress and warnings

  -h, --help              Show help message
```

### Examples

**Split with custom chunk size:**
```bash
python sql_splitter.py database_export.sql -s 5M
```

**Specify output directory:**
```bash
python sql_splitter.py database_export.sql -o ./cloudbeaver_uploads/
```

**For CloudBeaver (remove GO statements):**
```bash
python sql_splitter.py database_export.sql --strip-go -o ./cloudbeaver_uploads/
```

**Preview without creating files:**
```bash
python sql_splitter.py database_export.sql --dry-run
```

**Verbose output with auto-detected encoding:**
```bash
python sql_splitter.py database_export.sql -v
```

**Full example with all options:**
```bash
python sql_splitter.py database_export.sql -s 10M -o ./split_files/ -v
```

## Output

### File Naming

Input file: `database_export.sql`

Output files:
```
database_export_001.sql
database_export_002.sql
database_export_003.sql
...
```

Files are zero-padded for proper sorting (supports up to 999 files).

### File Headers

Each output file includes a metadata header:

```sql
-- Split file 1 of ?
-- Original: database_export.sql
-- Generated: 2026-01-17 14:30:00
-- Max size: 10.0 MB
-- Output encoding: utf-8

```

### Sample Output

```
==================================================
SQL File Splitter
==================================================

Input: database_export.sql (1.2 GB)
Target: 10.0 MB per file
Input encoding: utf-16-le (auto-detected)
Output encoding: utf-8
Converting utf-16-le → utf-8

Created: database_export_001.sql (9.8 MB)
Created: database_export_002.sql (9.9 MB)
Created: database_export_003.sql (9.7 MB)
...

==================================================
Completed!
==================================================
Created files: 125
Total batches: 15432
Average size: 9.8 MB

Output directory: /Users/franciscasao/Developer/scripts
Files are ready for CloudBeaver upload!
```

## Encoding Conversion

The tool automatically converts between encodings:

**Input Encoding (Auto-Detected):**
- UTF-16 LE/BE (common in SQL Server exports)
- UTF-8 (with or without BOM)
- Latin-1, CP1252, ISO-8859-1
- Detection via BOM and heuristics

**Output Encoding (UTF-8 by default):**
- All output files are UTF-8 unless specified otherwise with `--output-encoding`
- UTF-16 → UTF-8 conversion is automatic and transparent
- Reduces file size (UTF-8 is more space-efficient than UTF-16 for ASCII/Latin text)

**Benefits:**
- SQL Server 2008 R2 often exports as UTF-16 LE (~930 MB)
- UTF-8 output is ~50% smaller and more compatible
- CloudBeaver and most tools prefer UTF-8

**Example:**
```bash
# Input: 930 MB UTF-16 LE file
# Output: ~465 MB total in UTF-8 (95 files × ~5 MB each)
python3 sql_splitter.py script.sql -o output/
```

## How It Works

### State Machine Parser

The tool uses a state machine to correctly identify GO batch separators:

**States:**
- `NORMAL`: Default state, looking for GO
- `IN_STRING`: Inside string literal (ignores GO)
- `IN_LINE_COMMENT`: Inside `-- comment` (ignores GO)
- `IN_BLOCK_COMMENT`: Inside `/* comment */` (ignores GO)
- `IN_BRACKET_IDENTIFIER`: Inside `[identifier]` (ignores GO)

**GO Detection Rules:**
- Must be on its own line (whitespace allowed)
- Case-insensitive
- May have optional count: `GO 5`
- Only recognized in NORMAL state

### Streaming Architecture

1. Reads file line-by-line (memory efficient)
2. Processes each line through state machine
3. Accumulates batches separated by GO
4. Writes batches to output files when approaching size limit
5. Never splits a batch (preserves statement integrity)

### Edge Cases Handled

- **Escaped quotes in strings**: `'Don''t break'`
- **Nested comments**: `/* outer /* inner */ */`
- **Unicode strings**: `N'text'`
- **Multi-line procedures**: `CREATE PROCEDURE ... BEGIN ... END`
- **Oversized batches**: If a single batch exceeds max size, writes it as-is with warning
- **Files without trailing GO**: Handles final batch correctly
- **Unclosed contexts**: Warns about unclosed strings/comments

## Automated SQL Execution

**Recommended:** Instead of manually uploading files to CloudBeaver, use automated execution to bypass browser memory limitations and save time.

### Method 1: Python Script (sql_executor.py)

Directly connects to SQL Server and executes all files sequentially.

**Prerequisites:**
```bash
# One-time setup: Create virtual environment and install pyodbc
./setup_executor.sh
```

This creates a virtual environment and installs pyodbc (required to avoid Homebrew conflicts on macOS).

**Usage:**

**Option A: Wrapper script (easiest - auto-activates venv):**
```bash
# SQL Server in Docker
./run_executor.sh -d cabral/ -s localhost,1433 -D YourDatabase -u sa -p YourPassword -v

# Windows Authentication
./run_executor.sh -d ./split_files/ -s localhost -D mydb --trusted -v

# SQL Authentication (remote server)
./run_executor.sh -d ./split_files/ -s your-server.com -D mydb -u sa -p yourpassword -v
```

**Option B: Manual activation:**
```bash
# Activate virtual environment
source venv/bin/activate

# Run executor
python3 sql_executor.py -d cabral/ -s localhost,1433 -D YourDatabase -u sa -p YourPassword -v

# Deactivate when done
deactivate
```

**Features:**
- Automatic execution of all files in order
- Progress tracking with timing
- Error handling with option to continue
- No browser memory issues
- Much faster than manual upload

### Method 2: Shell Script with sqlcmd

Alternative for users with SQL Server command-line tools installed.

**Usage:**
```bash
# Windows Authentication
./execute_sql_files.sh ./split_files/ localhost mydb -E

# SQL Authentication
./execute_sql_files.sh ./split_files/ localhost mydb -U sa -P yourpassword
```

**Note:** Requires [sqlcmd](https://docs.microsoft.com/en-us/sql/tools/sqlcmd-utility) to be installed.

## CloudBeaver Upload Workflow (Manual Method)

**IMPORTANT:** CloudBeaver doesn't recognize `GO` as a valid SQL statement. Use `--strip-go` to remove GO batch separators from output files.

If you prefer using CloudBeaver's web interface (not recommended for large imports):

1. **Split your SQL file for CloudBeaver:**
   ```bash
   python sql_splitter.py database_export.sql --strip-go -o ./cloudbeaver_uploads/
   ```

2. **Upload files to CloudBeaver in order:**
   - Upload `database_export_001.sql`
   - Wait for completion
   - Upload `database_export_002.sql`
   - Continue sequentially through all files

3. **Verify data integrity:**
   - Check CloudBeaver for any SQL errors
   - Verify table counts and data

**Note:** If you see "Error: Incorrect syntax near 'GO'", you forgot to use `--strip-go` flag.

**Browser Memory Issues:** If CloudBeaver crashes or becomes unresponsive, use the automated execution methods above instead.

## Troubleshooting

### Encoding Errors

The tool automatically detects input file encoding (UTF-16, UTF-8, Latin-1, etc.) by checking the BOM and trying common encodings. Output files are UTF-8 by default.

In rare cases where auto-detection fails, you can manually specify the input encoding:

```bash
python sql_splitter.py database_export.sql --encoding latin-1
```

To use a different output encoding:

```bash
python sql_splitter.py database_export.sql --output-encoding utf-16
```

When verbose mode is enabled (`-v`), the encoding conversion is displayed:
```
Input encoding: utf-16-le (auto-detected)
Output encoding: utf-8
Converting utf-16-le → utf-8
```

### Insufficient Disk Space

The tool checks available disk space before starting. Ensure you have at least the input file size plus 10% available.

Note: When converting UTF-16 to UTF-8, output files are typically ~50% smaller than input, so you'll need less disk space than the input file size.

### Oversized Batches

If a single SQL statement exceeds the max chunk size:

```
Warning: Batch 42 is 15.2 MB (exceeds 10.0 MB)
```

This batch will be written to its own file. This is normal for large CREATE PROCEDURE or INSERT statements.

### Unclosed Contexts

If the file has syntax errors (unclosed strings, comments):

```
Warnings:
  - Unclosed block comment at end of file
```

Review the original SQL file for syntax errors.

## Testing

### Create Test Files

Simple test case:

```bash
cat > test_cases/simple.sql << 'EOF'
CREATE TABLE test1 (id INT)
GO
INSERT INTO test1 VALUES (1)
GO
INSERT INTO test1 VALUES (2)
GO
EOF
```

Edge cases test:

```bash
cat > test_cases/edge_cases.sql << 'EOF'
-- This GO is in a comment
INSERT INTO t VALUES ('GO')  -- GO in string
SELECT * FROM [GO]  -- GO as identifier
GO
CREATE PROCEDURE test AS BEGIN SELECT 1 END
GO
EOF
```

### Run Tests

```bash
# Test on simple file
python sql_splitter.py test_cases/simple.sql -v

# Test dry run
python sql_splitter.py test_cases/edge_cases.sql --dry-run

# Test split and verify
python sql_splitter.py test_cases/simple.sql -s 500
cat simple_*.sql > rejoined.sql
diff test_cases/simple.sql rejoined.sql
```

### Validate Split Files

1. Import each split file to CloudBeaver
2. Verify no SQL errors
3. Check data integrity

## Project Structure

```
scripts/
├── sql_splitter.py          # Main CLI script - split large SQL files
├── sql_executor.py          # Automated execution script (Python/pyodbc)
├── execute_sql_files.sh     # Automated execution script (bash/sqlcmd)
├── sql_parser.py            # State machine parser for GO detection
├── file_processor.py        # File I/O and chunking logic
├── requirements.txt         # Python dependencies
├── README.md               # This file
└── test_cases/             # Test SQL files
    ├── simple.sql
    ├── edge_cases.sql
    └── large_batch.sql
```

## Architecture

### sql_parser.py

- `ParserState` enum: Defines state machine states
- `SQLParser` class: State machine implementation
  - `process_line()`: Process a line and detect GO
  - `_update_state()`: Update state based on line content
  - `check_unclosed_contexts()`: Validate file syntax
- `stream_batches()`: Generator yielding SQL batches

### file_processor.py

- `parse_size()`: Parse size strings (10M, 5GB, etc.)
- `format_size()`: Format bytes to human-readable
- `SQLFileSplitter` class: Main splitting logic
  - `split()`: Execute the split operation
  - `_write_chunk()`: Write batch group to file
  - `_check_disk_space()`: Validate available space

### sql_splitter.py

- CLI interface using argparse
- Error handling and user feedback
- Statistics reporting

## Performance

- **Memory Usage**: < 100 MB for 1GB+ files (streaming architecture)
- **Processing Speed**: ~30-60 seconds for 1GB file on modern hardware
- **Output**: ~100-125 files for 1GB input with 10MB chunks

## License

This is a utility script for personal/internal use.

## Support

For issues or questions, review the troubleshooting section or examine the code comments.

## Version History

- **v1.0.0** (2026-01-17): Initial implementation
  - State machine parser for GO detection
  - Streaming file processing
  - CLI interface with argparse
  - Dry run mode
  - Comprehensive error handling
