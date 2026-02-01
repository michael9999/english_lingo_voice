from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from datetime import datetime


class Question(BaseModel):
    """A grammar question for the student"""
    id: int
    text: str
    expected_answer: str
    topic: str
    difficulty: Literal["easy", "medium", "hard"]


class StudentResponse(BaseModel):
    """Student's spoken response to a question"""
    audio_data: Optional[bytes] = None
    text: Optional[str] = None
    question_id: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class GrammarValidation(BaseModel):
    """Result of grammar validation"""
    is_correct: bool
    corrections: List[str] = []
    feedback: str
    student_answer: str
    expected_answer: str
    is_too_confused: bool = False  # Indicates if response was too unclear to correct


class AgentResponse(BaseModel):
    """Response from the AI voice agent"""
    text: str
    audio_url: Optional[str] = None
    should_continue: bool = True
    current_question_index: int
    score: int


class SessionStart(BaseModel):
    """Request to start a new session"""
    student_id: str
    questions: Optional[List[Question]] = None
    template_name: Optional[str] = None  # Use template instead of questions


class SessionState(BaseModel):
    """Current state of the conversation session"""
    session_id: str
    student_id: str
    questions: List[Question]
    current_question_index: int = 0
    score: int = 0
    conversation_history: List[dict] = []
    is_active: bool = True


class VoiceMessage(BaseModel):
    """Message sent over WebSocket"""
    type: Literal["audio", "text", "transcript", "status", "question", "feedback"]
    content: str
    metadata: Optional[dict] = None


class StorageRequest(BaseModel):
    """Request to store interaction data"""
    session_id: str
    student_id: str
    question_id: int
    question_text: str
    student_answer: str
    is_correct: bool
    corrections: List[str]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class StorageResponse(BaseModel):
    """Response from storage API"""
    success: bool
    message: str
    interaction_id: Optional[str] = None
