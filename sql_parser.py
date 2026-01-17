"""
SQL Server parser for detecting GO batch separators.

This module implements a state machine to correctly identify GO statements
in SQL Server 2008 R2 export files, accounting for GO appearing in:
- String literals: INSERT INTO t VALUES ('GO')
- Comments: -- GO or /* GO */
- Quoted identifiers: SELECT * FROM [GO]
"""

import re
from enum import Enum


class ParserState(Enum):
    """States for the SQL parser state machine."""
    NORMAL = "normal"
    IN_STRING = "in_string"
    IN_LINE_COMMENT = "in_line_comment"
    IN_BLOCK_COMMENT = "in_block_comment"
    IN_BRACKET_IDENTIFIER = "in_bracket_identifier"


class SQLParser:
    """
    State machine parser for SQL Server batch separators.

    Correctly identifies GO statements while accounting for context
    (strings, comments, identifiers).
    """

    # Pattern for GO statement: case-insensitive, on its own line, optional count
    GO_PATTERN = re.compile(r'^\s*GO\s*(\d+)?\s*$', re.IGNORECASE)

    def __init__(self):
        self.state = ParserState.NORMAL
        self.current_batch = []
        self.warnings = []

    def reset(self):
        """Reset parser to initial state."""
        self.state = ParserState.NORMAL
        self.current_batch = []
        self.warnings = []

    def process_line(self, line):
        """
        Process a single line and update parser state.

        Args:
            line: String containing a single line of SQL

        Returns:
            bool: True if this line is a batch boundary (GO statement)
        """
        self.current_batch.append(line)

        # Check if this is a GO statement in NORMAL state
        if self.state == ParserState.NORMAL:
            if self.GO_PATTERN.match(line):
                return True

        # Update state based on line content
        self._update_state(line)

        return False

    def _update_state(self, line):
        """
        Update parser state based on current line content.

        Handles transitions between NORMAL, IN_STRING, IN_LINE_COMMENT,
        IN_BLOCK_COMMENT, and IN_BRACKET_IDENTIFIER states.
        """
        i = 0
        while i < len(line):
            char = line[i]

            # Handle line comments
            if self.state == ParserState.NORMAL and i + 1 < len(line):
                if char == '-' and line[i + 1] == '-':
                    self.state = ParserState.IN_LINE_COMMENT
                    i += 2
                    continue

            # Line comments end at newline
            if self.state == ParserState.IN_LINE_COMMENT:
                if char == '\n':
                    self.state = ParserState.NORMAL
                i += 1
                continue

            # Handle block comments
            if self.state == ParserState.NORMAL and i + 1 < len(line):
                if char == '/' and line[i + 1] == '*':
                    self.state = ParserState.IN_BLOCK_COMMENT
                    i += 2
                    continue

            if self.state == ParserState.IN_BLOCK_COMMENT and i + 1 < len(line):
                if char == '*' and line[i + 1] == '/':
                    self.state = ParserState.NORMAL
                    i += 2
                    continue

            # Handle string literals (single quotes)
            if self.state == ParserState.NORMAL and char == "'":
                self.state = ParserState.IN_STRING
                i += 1
                continue

            if self.state == ParserState.IN_STRING:
                if char == "'":
                    # Check for escaped quote ''
                    if i + 1 < len(line) and line[i + 1] == "'":
                        i += 2  # Skip both quotes
                        continue
                    else:
                        self.state = ParserState.NORMAL
                i += 1
                continue

            # Handle bracket identifiers [identifier]
            if self.state == ParserState.NORMAL and char == '[':
                self.state = ParserState.IN_BRACKET_IDENTIFIER
                i += 1
                continue

            if self.state == ParserState.IN_BRACKET_IDENTIFIER:
                if char == ']':
                    # Check for escaped bracket ]]
                    if i + 1 < len(line) and line[i + 1] == ']':
                        i += 2
                        continue
                    else:
                        self.state = ParserState.NORMAL
                i += 1
                continue

            i += 1

    def get_current_batch(self):
        """
        Get the current accumulated batch of SQL statements.

        Returns:
            str: Complete SQL batch including all lines processed
        """
        return ''.join(self.current_batch)

    def clear_batch(self):
        """Clear the current batch buffer."""
        self.current_batch = []

    def is_batch_boundary(self, line):
        """
        Check if a line is a GO batch boundary in the current state.

        Args:
            line: String containing a single line of SQL

        Returns:
            bool: True if this is a valid GO statement
        """
        return (self.state == ParserState.NORMAL and
                self.GO_PATTERN.match(line))

    def check_unclosed_contexts(self):
        """
        Check for unclosed strings, comments, or identifiers.

        Returns:
            list: List of warning messages for unclosed contexts
        """
        warnings = []

        if self.state == ParserState.IN_STRING:
            warnings.append("Unclosed string literal at end of file")
        elif self.state == ParserState.IN_BLOCK_COMMENT:
            warnings.append("Unclosed block comment at end of file")
        elif self.state == ParserState.IN_BRACKET_IDENTIFIER:
            warnings.append("Unclosed bracket identifier at end of file")

        return warnings


def stream_batches(file_path, encoding='utf-8'):
    """
    Generator that yields SQL batches from a file without loading it entirely.

    This is a convenience function that uses SQLParser to split a file
    into batches separated by GO statements.

    Args:
        file_path: Path to SQL file
        encoding: File encoding (default: utf-8)

    Yields:
        tuple: (batch_content, batch_number, warnings)
    """
    parser = SQLParser()
    batch_number = 0

    with open(file_path, 'r', encoding=encoding) as f:
        for line in f:
            is_boundary = parser.process_line(line)

            if is_boundary:
                batch_content = parser.get_current_batch()
                batch_number += 1
                yield (batch_content, batch_number, [])
                parser.clear_batch()

        # Yield final batch if it exists (file without trailing GO)
        final_batch = parser.get_current_batch()
        if final_batch.strip():
            batch_number += 1
            warnings = parser.check_unclosed_contexts()
            yield (final_batch, batch_number, warnings)
