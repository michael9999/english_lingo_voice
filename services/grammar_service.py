import os
from typing import List
from openai import OpenAI
from models.schemas import GrammarValidation


class GrammarService:
    """Handle grammar validation and correction using LLM"""

    def __init__(self):
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set")

        self.client = OpenAI(api_key=self.openai_api_key)
        self.model = "gpt-4o-mini"  # Fast and cost-effective for grammar checking

    async def validate_answer(
        self,
        question: str,
        student_answer: str,
        expected_answer: str,
        context: str = ""
    ) -> GrammarValidation:
        """
        Validate student's answer for grammatical correctness

        Args:
            question: The original question asked
            student_answer: What the student said
            expected_answer: The expected/correct answer
            context: Additional context about the grammar topic

        Returns:
            GrammarValidation object with correctness, corrections, and feedback
        """

        prompt = f"""You are an English grammar teacher using implicit correction methodology.
A student was asked a question and gave an answer.

Question: {question}
Expected answer: {expected_answer}
Student's answer: {student_answer}
{f"Context: {context}" if context else ""}

Analyze the student's answer:

1. Is it grammatically correct? (yes/no)
2. Is the response too confused or unclear to correct? (if yes, we'll ask them to repeat more slowly)
3. If correctable, provide the corrected version of what the student ACTUALLY SAID (not the expected answer, but their sentence with grammar fixes)

Respond in JSON format:
{{
    "is_correct": true/false,
    "is_too_confused": true/false,
    "mistakes": ["mistake 1", "mistake 2"],
    "corrected_answer": "the corrected version of the student's actual sentence",
    "feedback": "If too confused, say 'too confused'. Otherwise leave empty."
}}

IMPORTANT:
- If is_too_confused is true, set feedback to "too confused"
- Be lenient with minor variations that are grammatically acceptable
- The corrected_answer should be the student's sentence with grammar fixes, not necessarily the expected answer
- Focus on grammatical correctness"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful English grammar teacher."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3  # Lower temperature for more consistent grammar checking
            )

            result = response.choices[0].message.content
            import json
            parsed = json.loads(result)

            return GrammarValidation(
                is_correct=parsed.get("is_correct", False),
                corrections=parsed.get("mistakes", []),
                feedback=parsed.get("feedback", ""),
                student_answer=student_answer,
                expected_answer=parsed.get("corrected_answer", expected_answer),
                is_too_confused=parsed.get("is_too_confused", False)
            )

        except Exception as e:
            print(f"Error in validate_answer: {e}")
            # Return a fallback response
            return GrammarValidation(
                is_correct=False,
                corrections=["Error validating answer"],
                feedback="Sorry, I couldn't check your answer. Please try again.",
                student_answer=student_answer,
                expected_answer=expected_answer
            )

    async def generate_praise(self, difficulty: str = "medium") -> str:
        """
        Generate varied praise responses to keep the interaction engaging
        """
        praise_options = {
            "easy": [
                "Great job!",
                "Well done!",
                "That's correct!",
                "Excellent!",
                "Perfect!"
            ],
            "medium": [
                "Great work!",
                "Well done!",
                "Excellent answer!",
                "That's right!",
                "Nicely done!",
                "You got it!"
            ],
            "hard": [
                "Excellent work!",
                "Outstanding!",
                "That's a perfect answer!",
                "Brilliant!",
                "You nailed it!",
                "Impressive!"
            ]
        }

        import random
        options = praise_options.get(difficulty, praise_options["medium"])
        return random.choice(options)

    async def format_correction(self, validation: GrammarValidation) -> str:
        """
        Format correction in a teaching-friendly way using implicit correction

        Returns a natural spoken correction that can be used as TTS
        Implicit style: repeat the corrected sentence with brief acknowledgment
        """
        if validation.is_correct:
            return ""

        # Check if response was too confused (indicated in feedback)
        if "too confused" in validation.feedback.lower() or "repeat more slowly" in validation.feedback.lower():
            return "I didn't quite catch that. Could you please repeat that more slowly?"

        # Implicit correction: just say the corrected sentence with brief acknowledgment
        # Example: "I went to school yesterday, good"
        return f"{validation.expected_answer}, good"

    async def check_simple_grammar(self, text: str) -> dict:
        """
        Quick grammar check for general text (not answer-specific)
        Useful for free-form responses
        """
        prompt = f"""Check this English text for grammar errors:
"{text}"

Provide:
1. Is it grammatically correct?
2. If not, what's wrong?
3. Corrected version

Respond in JSON format:
{{
    "is_correct": true/false,
    "errors": ["error 1", "error 2"],
    "corrected": "corrected text"
}}"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an English grammar checker."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.2
            )

            result = response.choices[0].message.content
            import json
            return json.loads(result)

        except Exception as e:
            print(f"Error in check_simple_grammar: {e}")
            return {
                "is_correct": False,
                "errors": ["Error checking grammar"],
                "corrected": text
            }
