import logging
from typing import List, Dict, Any
from sqlalchemy import text
from app.database import engine
from langchain_google_genai import ChatGoogleGenerativeAI  # pyrefly: ignore[missing-import]
from langchain_core.messages import HumanMessage, SystemMessage  # pyrefly: ignore[missing-import]
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Define the allowed schema to prevent the LLM from hallucinating or accessing sensitive tables.
ALLOWED_SCHEMA = """
CREATE TABLE users (
    id UUID PRIMARY KEY,
    full_name VARCHAR(100),
    email VARCHAR(255),
    role VARCHAR(50),
    department_id UUID,
    is_active BOOLEAN
);

CREATE TABLE departments (
    id UUID PRIMARY KEY,
    name VARCHAR(100),
    department_code VARCHAR(20)
);

CREATE TABLE timesheets (
    id UUID PRIMARY KEY,
    user_id UUID REFERENCES users(id),
    status VARCHAR(20),
    created_at TIMESTAMP
);

CREATE TABLE time_entries (
    id UUID PRIMARY KEY,
    timesheet_id UUID REFERENCES timesheets(id),
    day DATE,
    hours NUMERIC(5, 2),
    task_id UUID
);

CREATE TABLE tasks (
    id UUID PRIMARY KEY,
    name VARCHAR(255),
    status VARCHAR(50),
    priority VARCHAR(50),
    assignee_id UUID REFERENCES users(id)
);

CREATE TABLE projects (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255),
    description TEXT,
    status VARCHAR(50),
    start_date DATE,
    end_date DATE,
    created_by UUID REFERENCES users(id)
);

CREATE TABLE project_users (
    id UUID PRIMARY KEY,
    project_id INTEGER REFERENCES projects(id),
    user_id UUID REFERENCES users(id),
    role VARCHAR(50)
);
"""

def get_llm():
    """Initialize the Gemini LLM."""
    if not settings.gemini_api_key or settings.gemini_api_key == "your-gemini-api-key-here":
        raise ValueError("GEMINI_API_KEY is not properly configured.")
    return ChatGoogleGenerativeAI(
        model="gemini-3.6-flash",
        google_api_key=settings.gemini_api_key,
        temperature=0.0 # Low temperature for accurate SQL generation
    )

def generate_sql(question: str) -> str:
    """Generate a PostgreSQL query from a natural language question."""
    llm = get_llm()
    
    prompt = f"""You are an expert PostgreSQL developer. 
Your task is to generate a valid PostgreSQL query to answer the user's question.

Here is the schema of the permitted tables in the database:
{ALLOWED_SCHEMA}

Rules:
1. Return ONLY the raw SQL query. Do not include markdown formatting (like ```sql).
2. Do not include any explanations or conversational text.
3. Only use the tables and columns provided in the schema above.
4. If you need to filter by a specific user, assume the user will provide their name or context, but write standard SQL.
5. If the user's input is a simple greeting (like "hi", "hello") or cannot be answered using the database schema, return the exact string: NO_SQL_NEEDED

User's Question: {question}
"""
    
    response = llm.invoke([
        SystemMessage(content="You are a SQL generator bot that ONLY outputs raw PostgreSQL queries."),
        HumanMessage(content=prompt)
    ])
    
    # gemini-3.6-flash may return content as a list of blocks or a plain string
    raw_content = response.content
    if isinstance(raw_content, list):
        sql_query = "".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in raw_content
        ).strip()
    else:
        sql_query = raw_content.strip()

    # Clean up any potential markdown formatting the LLM might stubbornly include
    if sql_query.startswith("```sql"):
        sql_query = sql_query[6:]
    if sql_query.startswith("```"):
        sql_query = sql_query[3:]
    if sql_query.endswith("```"):
        sql_query = sql_query[:-3]
        
    return sql_query.strip()

def execute_sql(query: str) -> List[Dict[str, Any]]:
    """Execute the SQL query safely (Read-Only) and return the results."""
    # Basic safety check to prevent destructive operations
    forbidden_keywords = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE", "GRANT", "REVOKE"]
    query_upper = query.upper()
    if any(keyword in query_upper for keyword in forbidden_keywords):
        raise ValueError("Only SELECT queries are allowed for security reasons.")
        
    try:
        with engine.connect() as connection:
            result = connection.execute(text(query))
            # Convert result rows to a list of dicts
            keys = result.keys()
            data = [dict(zip(keys, row)) for row in result.fetchall()]
            return data
    except Exception as e:
        logger.error(f"Error executing SQL: {e}")
        return [{"error": str(e)}]

def generate_natural_language(question: str, raw_data: List[Dict[str, Any]]) -> str:
    """Convert the raw SQL result into a human-readable response using the LLM."""
    llm = get_llm()
    
    prompt = f"""You are a friendly and helpful AI assistant for the 'TimeSheet' application named 'Sergent'.
The user asked a question, and we queried the database to find the answer.

User's Question: {question}

Raw Database Result:
{raw_data}

Your task:
1. Read the raw database result.
2. Formulate a friendly, concise, and natural language response that directly answers the user's question.
3. If the raw data is empty, politely inform the user that no records were found.
4. If the raw data contains an error, apologize and say that you couldn't retrieve the information at this time.
5. Do NOT include SQL code or mention that you queried a database in your response. Just give the answer naturally.

Your Response:"""

    response = llm.invoke([
        SystemMessage(content="You are a friendly customer service bot named Sergent. You provide concise, natural language answers based on provided data."),
        HumanMessage(content=prompt)
    ])
    
    # gemini-3.6-flash may return content as a list of blocks or a plain string
    raw_content = response.content
    if isinstance(raw_content, list):
        return "".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in raw_content
        ).strip()
    return raw_content.strip()
