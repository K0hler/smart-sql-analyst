"""
Test script to verify the Smart SQL Analyst functionality
"""
from agent import SQLAgent
from database import get_db_schema
import os

# Configuration for local LLM or OpenAI
# Set these environment variables or modify these values:
API_BASE = os.getenv("LOCAL_LLM_API_BASE", None)  # Set to your local LLM API URL, or None for OpenAI
MODEL_NAME = os.getenv("LLM_MODEL_NAME", "gpt-4o")  # Change to your local model name if using local LLM
API_KEY = os.getenv("OPENAI_API_KEY", "sk-xxx")  # Use your actual OpenAI key or placeholder for local
DB_PATH = os.getenv("DB_PATH", "data/sales.db")  # Path to your database

# If using local LLM, you must set LOCAL_LLM_API_BASE
if API_BASE:
    print(f"Using local LLM at: {API_BASE}")
else:
    print(f"Using OpenAI model: {MODEL_NAME}")

print(f"Using database: {DB_PATH}")

# Set the API key for the session
os.environ["OPENAI_API_KEY"] = API_KEY

# Initialize the agent with appropriate configuration
agent = SQLAgent(
    db_path=DB_PATH,
    model_name=MODEL_NAME,
    api_base=API_BASE,
    api_key=API_KEY
)

print("Smart SQL Analyst Test")
print("=" * 50)

# Test queries
test_queries = [
    "What are the total sales by category?",
    "Show me the sales performance by manager",
    "What is the average price of products in each category?",
    "Show me sales over time",  # This should trigger a time series visualization
]

for i, query in enumerate(test_queries, 1):
    print(f"\nTest {i}: {query}")
    print("-" * 30)
    
    try:
        response = agent.ask(query)
        
        print(f"Generated SQL: {response['query']}")
        print(f"Answer: {response['answer']}")
        print(f"Data shape: {response['data'].shape}")
        print(f"Visualization suggestion: {response['visualization']}")
        
        if response['error']:
            print(f"Error: {response['error']}")
        
    except Exception as e:
        print(f"Error during test {i}: {str(e)}")

print("\nTest completed!")