from pydantic import BaseModel
from typing import Optional, Dict, Any
from enum import Enum


class ErrorCategory(str, Enum):
    """Categories of errors for better frontend handling"""
    VALIDATION = "validation"
    AUTHENTICATION = "authentication"
    CONFIGURATION = "configuration"
    SERVICE_UNAVAILABLE = "service_unavailable"
    INTERNAL_SERVER = "internal_server"
    NOT_FOUND = "not_found"
    RATE_LIMIT = "rate_limit"


class ErrorDetail(BaseModel):
    """Structured error response for better debugging"""
    category: ErrorCategory
    code: str
    message: str
    details: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    suggestion: Optional[str] = None
    trace_id: Optional[str] = None


class APIErrorResponse(BaseModel):
    """Standard API error response format"""
    error: ErrorDetail
    timestamp: str
    path: str


# Common error responses for reuse
COMMON_ERRORS = {
    "missing_exercise_data": ErrorDetail(
        category=ErrorCategory.VALIDATION,
        code="MISSING_EXERCISE_DATA",
        message="No exercise data, template name, or questions provided",
        suggestion="Include either 'exercise_data', 'template_name', or 'questions' in your request"
    ),

    "invalid_api_key": ErrorDetail(
        category=ErrorCategory.AUTHENTICATION,
        code="INVALID_API_KEY",
        message="Invalid or missing API key",
        suggestion="Provide a valid X-API-Key header"
    ),

    "template_not_found": ErrorDetail(
        category=ErrorCategory.NOT_FOUND,
        code="TEMPLATE_NOT_FOUND",
        message="Specified template not found",
        suggestion="Check available templates or use exercise_data instead"
    ),

    "agent_initialization_failed": ErrorDetail(
        category=ErrorCategory.CONFIGURATION,
        code="AGENT_INIT_FAILED",
        message="Voice agent failed to initialize",
        suggestion="Check exercise data format and required fields"
    ),

    "session_not_found": ErrorDetail(
        category=ErrorCategory.NOT_FOUND,
        code="SESSION_NOT_FOUND",
        message="Voice session not found",
        suggestion="Start a new session before attempting to connect"
    )
}