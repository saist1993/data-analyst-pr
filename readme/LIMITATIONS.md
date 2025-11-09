### Overall Framework & Current Limitations
    - Single-shot interaction (no conversational flow)
        - The system answers each question independently. There is no history or iterative refinement
    - Complex-path not implemented
        - Questions are classified by complexity, but the “complex” path is not yet implemented.
    - No multi database queries allowed.
    - No safeguards for large schemas
        - There are currently no limits or adaptive strategies for Very large schemas, Tables with many columns, Databases with many tables
        - In the future, we could use: Semantic and Sparse retrieval
    - Naive handling of large result sets
        - If an SQL query has no limit, the execution layer enforces a LIMIT clause. This can be semantically incorrect for some tasks
        - A more nuanced strategy is needed (e.g., aggregation queries without row limits, or two-step counting + sampling).

## SQL Tooling
    - Lightweight SQL repair LLM
        - On SQL errors, a small LLM is called with just the error string and query
        - This is intentionally minimal; in the future we could send schema context and possibly relevant error patterns, and provide previous corrected queries as examples
    - String-based safety checks for SQL
        - The execution engine blocks “dangerous” operations via simple string/regex checks (e.g., DROP, DELETE, UPDATE). Can miss some edge cases and cause false positive.
        - A more robust approach would parse the SQL (AST) or rely on DB permissions instead of ad-hoc pattern matching.
    - Does not perform any form of optimization. 

## Evaluation Framework
    - Single-query assumption:
        - The evaluator compares the final agent query and result to the expected SQL.
        - If the correct answer logically requires multiple queries, the current evaluation will likely mark it as incorrect because it only inspects the last step.

    - Strict row-count matching
    - No partial credit for partially correct results
        - There is no notion of “partial correctness” (e.g., 80% of rows match).
    - Order-insensitive comparison
        - Results are compared as sets, not sequences:
            - This is correct for many SQL tasks (where row order is irrelevant). But incorrect in case of ORDER BY semantics.

## LLM-as-Judge (Hallucination / Summary Check)
    - Unvalidated judge quality: Minimal prompt design and checks the summary. This should ideally be done in a more strucutred way such as using G-eval. And also manual checking
    - Scalability issues: For large result sets or many queries, including even the first 5 rows per query can be inefficient and token expensive

## Visualization Agent (No Guardrails Yet)
    - No validation on visualization logic. Currently it is a hope that the right data and correct columns is used.
    - Potential guard rails using the proided data variable. Could also be not an agent itself.