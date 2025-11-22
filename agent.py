import os
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from database import get_db_schema, init_db, test_connection
import pandas as pd
import sqlite3
from typing import Dict, Any


def generate_sql(query: str, schema: str, llm) -> str:
    """
    Generates SQL query from natural language using the provided LLM.
    """
    # Create the prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an expert SQL developer. Your task is to generate valid SQLite SQL queries based on user questions.

        Rules:
        1. Use only the tables and columns provided in the database schema
        2. Generate only valid SQL, no explanations or markdown formatting
        3. Always use proper table aliases if using JOINs
        4. Use appropriate date functions for SQLite if needed
        5. Use only existing tables from the provided schema. Do not make up tables or columns.
        6. Return only the SQL query without any additional text or markdown code block markers like ```sql or ```"""),
        ("user", """Generate a SQLite query based on the following question:

        Question: {query}

        Database Schema:
        {schema}

        SQL Query:""")
    ])

    # Create the chain
    chain = prompt | llm

    # Invoke the chain
    response = chain.invoke({"query": query, "schema": schema})

    # Extract the SQL from the response
    sql_query = response.content.strip()

    # Clean up markdown if present
    if sql_query.startswith("```sql"):
        sql_query = sql_query[7:]  # Remove ```sql
    if sql_query.endswith("```"):
        sql_query = sql_query[:-3]  # Remove ```

    return sql_query.strip()


class SQLAgent:
    """
    Main SQL Agent class that handles the entire process:
    1. Gets the database schema
    2. Generates SQL based on user query
    3. Executes the SQL
    4. Handles errors with self-correction
    5. Generates natural language response
    """

    def __init__(self, db_path: str = "data/sales.db", model_name: str = "gpt-4o", api_base: str = None, api_key: str = "sk-xxx"):
        self.db_path = db_path
        # Initialize the LLM with custom API base if provided (for local LLMs)
        if api_base:
            self.llm = ChatOpenAI(
                model=model_name,
                temperature=0,
                openai_api_base=api_base,
                openai_api_key=api_key
            )
        else:
            self.llm = ChatOpenAI(
                model=model_name,
                temperature=0,
                openai_api_key=api_key
            )

    def update_db_connection(self, db_path: str):
        """
        Updates the database connection to a new database file or connection string.
        """
        # Test connection to the new database
        if not test_connection(db_path):
            raise Exception(f"Cannot connect to database: {db_path}")

        self.db_path = db_path
    
    def _execute_sql(self, sql: str) -> pd.DataFrame:
        """
        Executes SQL query and returns results as a DataFrame.
        """
        conn = sqlite3.connect(self.db_path)
        df = pd.read_sql_query(sql, conn)
        conn.close()
        return df
    
    def _correct_sql(self, original_query: str, bad_sql: str, error_msg: str, schema: str) -> str:
        """
        Uses LLM to correct a faulty SQL query based on the error message.
        """
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert SQL developer. You generated an SQL query that resulted in an error.
            Your task is to fix the SQL query based on the error message.

            Rules:
            1. Use only the tables and columns provided in the database schema
            2. Generate only valid SQL, no explanations or markdown formatting
            3. Always use proper table aliases if using JOINs
            4. Use appropriate date functions for SQLite if needed
            5. Use only existing tables from the provided schema. Do not make up tables or columns.
            6. Return only the corrected SQL query without any additional text or markdown code block markers like ```sql or ```"""),
            ("user", """I generated the following SQL query:

            {bad_sql}

            Which resulted in this error:
            {error_msg}

            The original user question was:
            {original_query}

            Database Schema:
            {schema}

            Please provide a corrected SQL query:""")
        ])

        chain = prompt | self.llm
        response = chain.invoke({
            "bad_sql": bad_sql,
            "error_msg": error_msg,
            "original_query": original_query,
            "schema": schema
        })

        corrected_sql = response.content.strip()

        # Clean up markdown if present
        if corrected_sql.startswith("```sql"):
            corrected_sql = corrected_sql[7:]  # Remove ```sql
        if corrected_sql.endswith("```"):
            corrected_sql = corrected_sql[:-3]  # Remove ```

        return corrected_sql.strip()
    
    def _generate_answer(self, user_query: str, df: pd.DataFrame) -> str:
        """
        Generates a natural language answer based on the query and results.
        """
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a data analyst. Your task is to interpret the results of a SQL query
            and provide a clear, concise, natural language response to the user's question.

            Rules:
            1. Answer the original question based on the data
            2. Make the answer easy to understand
            3. Include relevant numbers and facts from the data
            4. Don't make up information, only use what's in the data"""),
            ("user", """User question: {query}

            Query results:
            {data}

            Provide a natural language answer:""")
        ])

        chain = prompt | self.llm
        response = chain.invoke({
            "query": user_query,
            "data": df.to_string()
        })

        return response.content.strip()

    def suggest_visualization(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyzes the DataFrame and suggests an appropriate visualization.
        Returns a dictionary with visualization type and column mappings.
        """
        if df.empty:
            return {"type": None, "info": "No data to visualize"}

        # Analyze the structure of the DataFrame
        columns = df.columns.tolist()
        dtypes = df.dtypes

        # Determine the appropriate visualization based on data types and structure
        if len(columns) >= 2:
            # Check if there's a date column (for time series) or categorical/numeric combination
            date_cols = [col for col in columns if 'date' in col.lower() or dtypes[col] == 'object' and pd.to_datetime(df[col], errors='coerce').notna().any()]
            numeric_cols = [col for col in columns if pd.api.types.is_numeric_dtype(dtypes[col])]
            categorical_cols = [col for col in columns if col not in numeric_cols]

            if date_cols and numeric_cols:
                # Time series data
                return {
                    "type": "line",
                    "x": date_cols[0],
                    "y": numeric_cols[0],
                    "info": f"Time series chart with {date_cols[0]} on x-axis and {numeric_cols[0]} on y-axis"
                }
            elif len(categorical_cols) > 0 and len(numeric_cols) > 0:
                # Bar chart for categorical vs numeric
                return {
                    "type": "bar",
                    "x": categorical_cols[0],
                    "y": numeric_cols[0],
                    "info": f"Bar chart with {categorical_cols[0]} on x-axis and {numeric_cols[0]} on y-axis"
                }
            elif len(numeric_cols) >= 2:
                # Scatter plot for numeric vs numeric
                return {
                    "type": "scatter",
                    "x": numeric_cols[0],
                    "y": numeric_cols[1],
                    "info": f"Scatter plot with {numeric_cols[0]} on x-axis and {numeric_cols[1]} on y-axis"
                }

        # Default to a simple table visualization if no clear pattern
        return {"type": "table", "info": "Data is best represented as a table"}
    
    def ask(self, user_query: str) -> Dict[str, Any]:
        """
        Main method that processes a user query and returns results.

        Returns a dictionary with:
        - query: the SQL query generated
        - data: DataFrame with results
        - answer: natural language answer
        - visualization: suggested visualization type and info
        - error: error message if any
        """
        schema = get_db_schema(self.db_path)
        max_retries = 3
        current_retry = 0

        # Generate initial SQL query
        sql_query = generate_sql(user_query, schema, self.llm)
        error_msg = None

        # Try to execute the SQL query, with retries for self-correction
        while current_retry <= max_retries:
            try:
                df = self._execute_sql(sql_query)
                break  # Success, break out of the retry loop
            except Exception as e:
                error_msg = str(e)
                if current_retry < max_retries:
                    print(f"SQL execution failed (attempt {current_retry + 1}): {error_msg}")
                    # Try to correct the SQL query
                    sql_query = self._correct_sql(user_query, sql_query, error_msg, schema)
                    current_retry += 1
                else:
                    # Max retries reached, return error
                    return {
                        "query": sql_query,
                        "data": pd.DataFrame(),
                        "answer": f"Error executing query after {max_retries} attempts: {error_msg}",
                        "visualization": {"type": None, "info": "No visualization due to error"},
                        "error": error_msg
                    }

        # Generate natural language answer
        answer = self._generate_answer(user_query, df)

        # Suggest visualization
        visualization = self.suggest_visualization(df)

        return {
            "query": sql_query,
            "data": df,
            "answer": answer,
            "visualization": visualization,
            "error": None
        }