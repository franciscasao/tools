/****** Simple Test Case ******/
-- Basic GO statements to test splitting

CREATE TABLE test1 (
    id INT PRIMARY KEY,
    name NVARCHAR(100)
)
GO

INSERT INTO test1 VALUES (1, N'First')
GO

INSERT INTO test1 VALUES (2, N'Second')
GO

INSERT INTO test1 VALUES (3, N'Third')
GO

CREATE TABLE test2 (
    id INT PRIMARY KEY,
    description NVARCHAR(200)
)
GO

INSERT INTO test2 VALUES (1, N'Description 1')
GO

INSERT INTO test2 VALUES (2, N'Description 2')
GO
