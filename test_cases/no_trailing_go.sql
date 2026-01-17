/****** No Trailing GO Test ******/
-- Tests handling of SQL file that doesn't end with GO

CREATE TABLE test_no_trailing (
    id INT PRIMARY KEY,
    value NVARCHAR(100)
)
GO

INSERT INTO test_no_trailing VALUES (1, N'First')
GO

INSERT INTO test_no_trailing VALUES (2, N'Second')
GO

-- Final statement without GO
INSERT INTO test_no_trailing VALUES (3, N'Last - no GO after this')