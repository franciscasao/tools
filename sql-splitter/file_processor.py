"""
File processor for splitting large SQL files into chunks.

Handles streaming I/O, batch accumulation, and output file generation
while maintaining SQL statement integrity.
"""

import os
import re
from datetime import datetime
from pathlib import Path
from sql_parser import stream_batches


def detect_encoding(file_path, sample_size=8192):
    """
    Automatically detect file encoding by checking BOM and trying common encodings.

    Args:
        file_path: Path to the file
        sample_size: Number of bytes to read for detection (default: 8KB)

    Returns:
        str: Detected encoding name
    """
    file_path = Path(file_path)

    # Read raw bytes for BOM detection
    with open(file_path, 'rb') as f:
        raw_bytes = f.read(min(sample_size, file_path.stat().st_size))

    # Check for BOM (Byte Order Mark)
    if raw_bytes.startswith(b'\xff\xfe'):
        return 'utf-16-le'
    elif raw_bytes.startswith(b'\xfe\xff'):
        return 'utf-16-be'
    elif raw_bytes.startswith(b'\xef\xbb\xbf'):
        return 'utf-8-sig'  # UTF-8 with BOM
    elif raw_bytes.startswith(b'\xff\xfe\x00\x00'):
        return 'utf-32-le'
    elif raw_bytes.startswith(b'\x00\x00\xfe\xff'):
        return 'utf-32-be'

    # Try common encodings in order of likelihood for SQL files
    encodings_to_try = [
        'utf-8',
        'utf-16',  # Will auto-detect LE/BE
        'latin-1',
        'cp1252',  # Windows-1252
        'iso-8859-1',
    ]

    for encoding in encodings_to_try:
        try:
            raw_bytes.decode(encoding)
            return encoding
        except (UnicodeDecodeError, LookupError):
            continue

    # Fallback to latin-1 (it accepts all byte values)
    return 'latin-1'


def parse_size(size_str):
    """
    Parse size string like '10M', '5MB', '1G' into bytes.

    Args:
        size_str: String like '10M', '5MB', '1G', '500K'

    Returns:
        int: Size in bytes
    """
    size_str = size_str.upper().strip()

    # Remove 'B' suffix if present
    if size_str.endswith('B'):
        size_str = size_str[:-1]

    # Extract number and unit
    units = {'K': 1024, 'M': 1024**2, 'G': 1024**3}

    for unit, multiplier in units.items():
        if size_str.endswith(unit):
            number = float(size_str[:-1])
            return int(number * multiplier)

    # If no unit, assume bytes
    return int(size_str)


def format_size(bytes_size):
    """
    Format byte size into human-readable string.

    Args:
        bytes_size: Size in bytes

    Returns:
        str: Formatted size like '10.5 MB'
    """
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.1f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.1f} TB"


class SQLFileSplitter:
    """
    Splits large SQL files into smaller chunks while preserving statement integrity.
    """

    def __init__(self, input_file, max_size='10M', output_dir=None,
                 encoding=None, output_encoding='utf-8', strip_go=False,
                 dry_run=False, verbose=False):
        """
        Initialize the SQL file splitter.

        Args:
            input_file: Path to input SQL file
            max_size: Maximum size per output file (default: '10M')
            output_dir: Output directory (default: same as input file)
            encoding: Input file encoding (default: auto-detect)
            output_encoding: Output file encoding (default: utf-8)
            strip_go: If True, remove GO statements from output (default: False)
            dry_run: If True, preview without creating files
            verbose: If True, show detailed progress
        """
        self.input_file = Path(input_file)
        self.max_size_bytes = parse_size(max_size) if isinstance(max_size, str) else max_size
        self.output_dir = Path(output_dir) if output_dir else self.input_file.parent
        self.dry_run = dry_run
        self.verbose = verbose
        self.strip_go = strip_go

        # Auto-detect input encoding if not specified
        if encoding is None:
            self.input_encoding = detect_encoding(self.input_file)
            self.encoding_detected = True
        else:
            self.input_encoding = encoding
            self.encoding_detected = False

        self.output_encoding = output_encoding

        # Statistics
        self.file_count = 0
        self.total_batches = 0
        self.warnings = []
        self.oversized_batches = []

    def _generate_output_filename(self, file_number):
        """
        Generate output filename with zero-padded numbering.

        Args:
            file_number: File sequence number

        Returns:
            Path: Output file path
        """
        base_name = self.input_file.stem
        extension = self.input_file.suffix
        # Use 3-digit padding (supports up to 999 files)
        filename = f"{base_name}_{file_number:03d}{extension}"
        return self.output_dir / filename

    def _create_file_header(self, file_number, total_files, original_name):
        """
        Create metadata header for output files.

        Args:
            file_number: Current file number
            total_files: Total number of output files (or None if unknown)
            original_name: Original input filename

        Returns:
            str: Header comment block
        """
        total_str = str(total_files) if total_files else "?"
        header = f"""-- Split file {file_number} of {total_str}
-- Original: {original_name}
-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
-- Max size: {format_size(self.max_size_bytes)}
-- Output encoding: {self.output_encoding}

"""
        return header

    def split(self):
        """
        Split the SQL file into chunks.

        Returns:
            dict: Statistics about the split operation
        """
        if not self.input_file.exists():
            raise FileNotFoundError(f"Input file not found: {self.input_file}")

        # Check available disk space
        if not self.dry_run:
            self._check_disk_space()

        # Create output directory if needed
        if not self.dry_run:
            self.output_dir.mkdir(parents=True, exist_ok=True)

        # Process file
        if self.verbose:
            input_size = self.input_file.stat().st_size
            print(f"Input: {self.input_file.name} ({format_size(input_size)})")
            print(f"Target: {format_size(self.max_size_bytes)} per file")
            if self.encoding_detected:
                print(f"Input encoding: {self.input_encoding} (auto-detected)")
            else:
                print(f"Input encoding: {self.input_encoding}")
            print(f"Output encoding: {self.output_encoding}")
            if self.input_encoding != self.output_encoding:
                print(f"Converting {self.input_encoding} → {self.output_encoding}")
            print()

        current_chunk = []
        current_size = 0
        self.file_count = 0

        for batch_content, batch_num, warnings in stream_batches(self.input_file, self.input_encoding):
            batch_size = len(batch_content.encode(self.output_encoding))
            self.total_batches = batch_num

            # Track warnings
            if warnings:
                self.warnings.extend(warnings)

            # Check if this single batch exceeds max size
            if batch_size > self.max_size_bytes:
                self.oversized_batches.append({
                    'batch_num': batch_num,
                    'size': batch_size
                })
                if self.verbose:
                    print(f"Warning: Batch {batch_num} is {format_size(batch_size)} "
                          f"(exceeds {format_size(self.max_size_bytes)})")

            # If adding this batch would exceed max size, write current chunk
            if current_chunk and (current_size + batch_size) > self.max_size_bytes:
                self._write_chunk(current_chunk, current_size)
                current_chunk = []
                current_size = 0

            # Add batch to current chunk
            current_chunk.append(batch_content)
            current_size += batch_size

        # Write final chunk
        if current_chunk:
            self._write_chunk(current_chunk, current_size)

        return self._get_statistics()

    def _strip_go_from_batch(self, batch):
        """
        Remove GO statements from a batch string.

        Args:
            batch: SQL batch string

        Returns:
            str: Batch with GO statements removed
        """
        # Pattern for GO statement: case-insensitive, on its own line, optional count
        go_pattern = re.compile(r'^\s*GO\s*(\d+)?\s*$', re.IGNORECASE | re.MULTILINE)
        return go_pattern.sub('', batch)

    def _write_chunk(self, batches, size):
        """
        Write a chunk of batches to an output file.

        Args:
            batches: List of SQL batch strings
            size: Total size of the chunk in bytes
        """
        self.file_count += 1

        if self.dry_run:
            if self.verbose:
                print(f"[DRY RUN] Would create: {self._generate_output_filename(self.file_count).name} "
                      f"({format_size(size)})")
            return

        output_file = self._generate_output_filename(self.file_count)

        with open(output_file, 'w', encoding=self.output_encoding) as f:
            # Write header
            header = self._create_file_header(
                self.file_count,
                None,  # We don't know total count yet
                self.input_file.name
            )
            f.write(header)

            # Write batches
            for batch in batches:
                if self.strip_go:
                    batch = self._strip_go_from_batch(batch)
                f.write(batch)

        if self.verbose:
            print(f"Created: {output_file.name} ({format_size(size)})")

    def _check_disk_space(self):
        """
        Check if there's enough disk space for the operation.

        Raises:
            IOError: If insufficient disk space
        """
        input_size = self.input_file.stat().st_size
        stat = os.statvfs(self.output_dir)
        available = stat.f_bavail * stat.f_frsize

        # We need at least the input file size plus some overhead
        required = input_size * 1.1  # 10% overhead for headers

        if available < required:
            raise IOError(
                f"Insufficient disk space. "
                f"Required: {format_size(required)}, "
                f"Available: {format_size(available)}"
            )

    def _get_statistics(self):
        """
        Get statistics about the split operation.

        Returns:
            dict: Statistics including file count, sizes, warnings
        """
        avg_size = 0
        if self.file_count > 0:
            input_size = self.input_file.stat().st_size
            avg_size = input_size / self.file_count

        return {
            'file_count': self.file_count,
            'total_batches': self.total_batches,
            'average_size': avg_size,
            'warnings': self.warnings,
            'oversized_batches': self.oversized_batches,
            'input_file': str(self.input_file),
            'output_dir': str(self.output_dir)
        }


def split_sql_file(input_file, max_size='10M', output_dir=None,
                   encoding=None, output_encoding='utf-8', strip_go=False,
                   dry_run=False, verbose=False):
    """
    Convenience function to split a SQL file.

    Args:
        input_file: Path to input SQL file
        max_size: Maximum size per output file (default: '10M')
        output_dir: Output directory (default: same as input file)
        encoding: Input file encoding (default: auto-detect)
        output_encoding: Output file encoding (default: utf-8)
        strip_go: If True, remove GO statements from output (default: False)
        dry_run: If True, preview without creating files
        verbose: If True, show detailed progress

    Returns:
        dict: Statistics about the split operation
    """
    splitter = SQLFileSplitter(
        input_file=input_file,
        max_size=max_size,
        output_dir=output_dir,
        encoding=encoding,
        output_encoding=output_encoding,
        strip_go=strip_go,
        dry_run=dry_run,
        verbose=verbose
    )

    return splitter.split()
