/****** Large Batch Test ******/
-- Simulates a large INSERT statement that exceeds chunk size
-- This tests the warning system for oversized batches

CREATE TABLE large_data (
    id INT PRIMARY KEY,
    data NVARCHAR(MAX)
)
GO

-- This would be a very large INSERT in practice
-- For testing purposes, we'll create a reasonable example
INSERT INTO large_data VALUES (1, N'Data row 1 with some content')
INSERT INTO large_data VALUES (2, N'Data row 2 with some content')
INSERT INTO large_data VALUES (3, N'Data row 3 with some content')
INSERT INTO large_data VALUES (4, N'Data row 4 with some content')
INSERT INTO large_data VALUES (5, N'Data row 5 with some content')
-- In a real export, this would continue for many rows
-- potentially exceeding 10MB in a single batch
GO

CREATE PROCEDURE LargeProcedure
AS
BEGIN
    -- Large stored procedure
    DECLARE @counter INT = 0

    WHILE @counter < 1000
    BEGIN
        INSERT INTO large_data VALUES (@counter, N'Generated data')
        SET @counter = @counter + 1
    END

    SELECT * FROM large_data ORDER BY id

    -- More complex logic here...
    IF EXISTS (SELECT 1 FROM large_data WHERE id > 500)
    BEGIN
        UPDATE large_data SET data = N'Updated' WHERE id > 500
    END
END
GO
