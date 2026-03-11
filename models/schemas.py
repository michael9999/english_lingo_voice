from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from datetime import datetime


class Question(BaseModel):
    """A grammar question for the student"""
    id: int
    text: str
    expected_answer: str = ""
    topic: str = "general"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    translation: Optional[str] = None  # Translation in user's language
    hints: List[str] = []  # Hints to help the student
    expectedTopics: List[str] = []  # Topics the answer should cover


class AIVoiceConfig(BaseModel):
    """AI voice configuration from exercise JSON"""
    personality: str = "friendly_teacher"
    speakingSpeed: str = "normal"  # "slow", "normal", "fast"
    voice_id: Optional[str] = None  # Override default voice


class ScoringCriteria(BaseModel):
    """Scoring weights for evaluation"""
    grammar: float = 0.4
    pronunciation: float = 0.3
    fluency: float = 0.3


class AIInstructions(BaseModel):
    """Custom AI instructions from exercise JSON - supports node-breakdown.md fields"""
    task: str = "Conduct a speaking exercise conversation"
    objective: Optional[str] = None
    conversation_prompt: Optional[str] = None
    personality: str = "friendly_teacher"
    speaking_speed: str = "normal"
    instructions: List[str] = []  # Custom instruction list

    # Node-specific instruction fields from your breakdown
    greeting: Optional[str] = None  # Specific greeting instructions
    presentation: Optional[str] = None  # Specific presentation instructions
    question_specific_instructions: List[str] = []  # Per-question instructions
    process_user_answer_instructions: List[str] = []  # Answer processing instructions

    # Behavioral controls
    enforce_strict_grading: bool = True
    require_complete_sentences: bool = True
    max_retry_attempts: int = 3
    correction_style: Literal["implicit", "explicit", "gentle"] = "implicit"


class ExerciseConfig(BaseModel):
    """Full exercise configuration from frontend JSON"""
    id: Optional[str] = None
    prompt: Optional[str] = None
    lesson_aim: Optional[str] = None
    target_language: str = "english"
    user_language: str = "french"
    level: str = "a1"  # CEFR level
    category: Optional[str] = None
    templateName: Optional[str] = None
    aiVoiceConfig: Optional[AIVoiceConfig] = None
    scoringCriteria: Optional[ScoringCriteria] = None
    aiInstructions: Optional[AIInstructions] = None
    questions: List[dict] = []  # Raw questions from JSON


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
    grammar_score: float = 0.0  # Score from 0.0 to 1.0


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
    exercise_data: Optional[dict] = None  # Full exercise data from frontend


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
