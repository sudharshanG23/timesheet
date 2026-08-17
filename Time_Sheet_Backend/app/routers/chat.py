from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
import logging
from app.services.llm_service import generate_sql, execute_sql, generate_natural_language
from app.models.user import User
from app.utils import get_current_active_user

logger = logging.getLogger(__name__)

router = APIRouter()

class ChatRequest(BaseModel):
    question: str

class ChatResponse(BaseModel):
    answer: str

@router.post("/ask", response_model=ChatResponse)
async def ask_chat_assistant(
    request: ChatRequest,
    current_user: User = Depends(get_current_active_user)
):
    """
    Endpoint for the AI Chat Assistant using Text-to-SQL logic.
    """
    try:
        logger.info(f"User {current_user.id} asked: {request.question}")
        
        # 1. Generate SQL
        sql_query = generate_sql(request.question)
        logger.info(f"Generated SQL: {sql_query}")
        
        # 2. Execute SQL if needed
        if sql_query == "NO_SQL_NEEDED":
            raw_data = [{"message": "The user just said a greeting or asked an off-topic question. Respond in a friendly way, saying you are the TimeSheet AI assistant and can help answer questions about employees, tasks, timesheets, and departments."}]
        else:
            raw_data = execute_sql(sql_query)
        logger.info(f"Raw DB Result: {raw_data}")
        
        # 3. Generate Natural Language Response
        final_answer = generate_natural_language(request.question, raw_data)
        logger.info(f"Final Answer: {final_answer}")
        
        return ChatResponse(answer=final_answer)
        
    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}", exc_info=True)
        # Fallback friendly response
        return ChatResponse(
            answer="I'm sorry, I ran into a bit of trouble finding the answer to that. Please try asking in a different way or check back later."
        )
