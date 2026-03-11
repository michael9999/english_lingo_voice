"""
Enhanced error handling utilities for better development experience
"""
import traceback
import uuid
from datetime import datetime
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from models.error_models import ErrorDetail, ErrorCategory, APIErrorResponse, COMMON_ERRORS
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VoiceAPIException(Exception):
    """Custom exception with structured error details"""

    def __init__(self, error_detail: ErrorDetail, status_code: int = 500):
        self.error_detail = error_detail
        self.status_code = status_code
        self.trace_id = str(uuid.uuid4())
        super().__init__(error_detail.message)


def create_error_response(
    error_detail: ErrorDetail,
    request_path: str,
    trace_id: str = None,
    additional_context: dict = None
) -> APIErrorResponse:
    """Create a structured error response"""
    if trace_id is None:
        trace_id = str(uuid.uuid4())

    # Add additional context if provided
    if additional_context and error_detail.context:
        error_detail.context.update(additional_context)
    elif additional_context:
        error_detail.context = additional_context

    error_detail.trace_id = trace_id

    return APIErrorResponse(
        error=error_detail,
        timestamp=datetime.utcnow().isoformat(),
        path=request_path
    )


def log_error(error_detail: ErrorDetail, exception: Exception = None, trace_id: str = None):
    """Enhanced error logging with context"""
    log_data = {
        "trace_id": trace_id or error_detail.trace_id,
        "category": error_detail.category,
        "code": error_detail.code,
        "message": error_detail.message,
        "details": error_detail.details,
        "context": error_detail.context
    }

    logger.error(f"API Error: {log_data}")

    if exception:
        logger.error(f"Exception details: {traceback.format_exc()}")


def handle_voice_agent_error(exception: Exception, context: dict = None) -> ErrorDetail:
    """Handle voice agent specific errors with better categorization"""
    error_msg = str(exception)
    trace_id = str(uuid.uuid4())

    # Categorize common voice agent errors
    if "object has no attribute" in error_msg:
        return ErrorDetail(
            category=ErrorCategory.CONFIGURATION,
            code="CONFIG_ACCESS_ERROR",
            message="Configuration data format error",
            details=f"Error accessing configuration: {error_msg}",
            context=context,
            suggestion="Check that all required fields are present in exercise_data",
            trace_id=trace_id
        )

    elif "not defined" in error_msg:
        return ErrorDetail(
            category=ErrorCategory.INTERNAL_SERVER,
            code="MISSING_DEPENDENCY",
            message="Internal dependency missing",
            details=f"Missing import or variable: {error_msg}",
            context=context,
            suggestion="This is a server configuration issue, please contact support",
            trace_id=trace_id
        )

    elif "validation" in error_msg.lower():
        return ErrorDetail(
            category=ErrorCategory.VALIDATION,
            code="VALIDATION_ERROR",
            message="Data validation failed",
            details=error_msg,
            context=context,
            suggestion="Check the format of your exercise data",
            trace_id=trace_id
        )

    else:
        # Generic agent error
        return ErrorDetail(
            category=ErrorCategory.INTERNAL_SERVER,
            code="AGENT_RUNTIME_ERROR",
            message="Voice agent runtime error",
            details=error_msg,
            context=context,
            suggestion="Try again or contact support if the issue persists",
            trace_id=trace_id
        )


async def exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors"""
    from fastapi import HTTPException

    trace_id = str(uuid.uuid4())

    if isinstance(exc, VoiceAPIException):
        log_error(exc.error_detail, exc, trace_id)
        response = create_error_response(exc.error_detail, request.url.path, trace_id)
        return JSONResponse(
            status_code=exc.status_code,
            content=response.dict()
        )

    # Handle FastAPI HTTPExceptions (from middleware, etc.)
    if isinstance(exc, HTTPException):
        # Map status codes to error categories
        if exc.status_code == 401:
            category = ErrorCategory.AUTHENTICATION
            code = "INVALID_API_KEY"
            suggestion = "Provide a valid X-API-Key header"
        elif exc.status_code == 403:
            category = ErrorCategory.AUTHENTICATION
            code = "FORBIDDEN"
            suggestion = "Check your API key permissions"
        elif exc.status_code == 404:
            category = ErrorCategory.NOT_FOUND
            code = "RESOURCE_NOT_FOUND"
            suggestion = "Check the endpoint URL and resource ID"
        elif exc.status_code == 422:
            category = ErrorCategory.VALIDATION
            code = "VALIDATION_ERROR"
            suggestion = "Check your request format and required fields"
        else:
            category = ErrorCategory.INTERNAL_SERVER
            code = "HTTP_ERROR"
            suggestion = "Please try again or contact support"

        error_detail = ErrorDetail(
            category=category,
            code=code,
            message=exc.detail or "Request failed",
            details=f"HTTP {exc.status_code}: {exc.detail}",
            trace_id=trace_id,
            suggestion=suggestion
        )

        log_error(error_detail, exc, trace_id)
        response = create_error_response(error_detail, request.url.path, trace_id)

        return JSONResponse(
            status_code=exc.status_code,
            content=response.dict()
        )

    # Handle unexpected errors
    error_detail = ErrorDetail(
        category=ErrorCategory.INTERNAL_SERVER,
        code="UNEXPECTED_ERROR",
        message="An unexpected error occurred",
        details=str(exc),
        trace_id=trace_id,
        suggestion="Please try again or contact support"
    )

    log_error(error_detail, exc, trace_id)
    response = create_error_response(error_detail, request.url.path, trace_id)

    return JSONResponse(
        status_code=500,
        content=response.dict()
    )


# Helper functions for common errors
def raise_missing_exercise_data():
    """Raise standardized missing exercise data error"""
    raise VoiceAPIException(COMMON_ERRORS["missing_exercise_data"], 400)


def raise_invalid_api_key():
    """Raise standardized invalid API key error"""
    raise VoiceAPIException(COMMON_ERRORS["invalid_api_key"], 401)


def raise_template_not_found(template_name: str):
    """Raise standardized template not found error"""
    error = COMMON_ERRORS["template_not_found"].copy()
    error.context = {"template_name": template_name}
    error.details = f"Template '{template_name}' not found"
    raise VoiceAPIException(error, 404)


def raise_session_not_found(session_id: str):
    """Raise standardized session not found error"""
    error = COMMON_ERRORS["session_not_found"].copy()
    error.context = {"session_id": session_id}
    error.details = f"Session '{session_id}' not found"
    raise VoiceAPIException(error, 404)


def raise_agent_initialization_error(original_error: Exception, context: dict = None):
    """Raise standardized agent initialization error with detailed context"""
    error_detail = handle_voice_agent_error(original_error, context)
    raise VoiceAPIException(error_detail, 500)