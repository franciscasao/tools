/****** Edge Cases Test ******/
-- Tests GO in various contexts that should NOT be treated as batch separators

-- Test 1: GO in line comment
CREATE TABLE test_comments (id INT)
-- This GO should be ignored
GO

-- Test 2: GO in block comment
INSERT INTO test_comments VALUES (1)
/* This GO should also be ignored */
GO

-- Test 3: GO in string literal
INSERT INTO test_comments VALUES (2)
INSERT INTO messages VALUES ('User said GO away')
GO

-- Test 4: GO in quoted identifier
CREATE TABLE [GO] (
    id INT PRIMARY KEY,
    value NVARCHAR(50)
)
GO

SELECT * FROM [GO]
GO

-- Test 5: Escaped quotes in strings
INSERT INTO messages VALUES ('Don''t stop now')
INSERT INTO messages VALUES ('She said ''GO'' loudly')
GO

-- Test 6: Unicode strings
INSERT INTO messages VALUES (N'Unicode: GO字')
GO

-- Test 7: Multi-line CREATE PROCEDURE
CREATE PROCEDURE TestProcedure
AS
BEGIN
    -- GO inside procedure
    SELECT 'GO' AS command
    INSERT INTO log VALUES ('GO executed')
END
GO

-- Test 8: GO with count (should work)
CREATE TABLE temp (id INT)
GO 3

-- Test 9: Mixed case GO
insert into temp values (1)
Go
insert into temp values (2)
go
insert into temp values (3)
GO

-- Test 10: GO with whitespace
CREATE TABLE whitespace_test (id INT)
    GO
INSERT INTO whitespace_test VALUES (1)
	GO

-- Test 11: Nested block comments
/* Outer comment
   /* Inner GO comment */
   Still in comment GO
*/
INSERT INTO test VALUES (99)
GO

-- Test 12: String with single quotes and GO
INSERT INTO complex VALUES ('It''s a ''GO'' command')
GO

-- Test 13: Multiple statements before GO
CREATE TABLE multi (id INT); INSERT INTO multi VALUES (1); SELECT * FROM multi
GO
