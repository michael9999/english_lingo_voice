import re
from typing import List, Dict
from models.schemas import Question


class ConversationTemplate:
    """Represents a complete conversation template with intro, questions, and outro"""

    def __init__(self, title: str, objective: str, greeting: str, questions: List[Dict], closing: str):
        self.title = title
        self.objective = objective
        self.greeting = greeting
        self.questions = questions  # List of {ai_text, verb, example_response}
        self.closing = closing


def parse_question_file(file_path: str) -> List[ConversationTemplate]:
    """
    Parse the question_answer_examples.txt file format

    Returns a list of ConversationTemplate objects
    """

    with open(file_path, 'r', encoding='utf-8') as f:
        lines = [line.rstrip() for line in f.readlines()]

    templates = []
    current_title = None
    current_objective = None
    current_greeting = None
    questions = []
    current_closing = None

    i = 0
    while i < len(lines):
        line = lines[i].strip()

        # Skip empty lines
        if not line:
            i += 1
            continue

        # Check for title (line with no prefix and not empty)
        if not line.startswith(('A.I:', 'Student', 'Objective:', 'Topic:', 'Instructions:', 'Action:')):
            # Save previous template if exists
            if current_title and questions:
                templates.append(ConversationTemplate(
                    title=current_title,
                    objective=current_objective or "",
                    greeting=current_greeting or "",
                    questions=questions,
                    closing=current_closing or ""
                ))

            # Start new template
            current_title = line
            current_objective = None
            current_greeting = None
            questions = []
            current_closing = None
            i += 1
            continue

        # Parse objective/topic/instructions
        if line.startswith(('Objective:', 'Topic:', 'Instructions:', 'Action:')):
            obj_text = re.sub(r'^(Objective|Topic|Instructions|Action):\s*', '', line)
            if current_objective:
                current_objective += " " + obj_text
            else:
                current_objective = obj_text
            i += 1
            continue

        # Parse A.I. lines
        if line.startswith('A.I:'):
            ai_text = line.split('A.I:', 1)[1].strip()

            # Check if this is the greeting
            if not current_greeting and (ai_text.startswith('Hello') or ai_text.startswith('Hi')):
                current_greeting = ai_text
                i += 1
                continue

            # Check if this is the closing
            if 'Great work!' in ai_text or 'Fantastic!' in ai_text or 'End of practice' in ai_text:
                current_closing = ai_text
                i += 1
                continue

            # Extract verb if in inline format "1. Verb: GO (went) A.I: question"
            verb = None
            verb_match = re.search(r'Verb:\s*(\w+)\s*\([^)]+\)\s*A\.I:', line)
            if verb_match:
                verb = verb_match.group(1).upper()
                # Extract the actual question after "A.I:"
                ai_text = re.sub(r'.*A\.I:\s*', '', line)

            # Extract example response if in inline format
            example_response = None
            example_match = re.search(r'e\.g\.,?\s*"([^"]+)"', line)
            if example_match:
                example_response = example_match.group(1)

            questions.append({
                'ai_text': ai_text,
                'verb': verb,
                'example_response': example_response
            })

        i += 1

    # Save last template
    if current_title and questions:
        templates.append(ConversationTemplate(
            title=current_title,
            objective=current_objective or "",
            greeting=current_greeting or "",
            questions=questions,
            closing=current_closing or ""
        ))

    return templates


def template_to_questions(template: ConversationTemplate) -> List[Question]:
    """
    Convert a ConversationTemplate to a list of Question objects
    """
    questions = []

    for i, q in enumerate(template.questions):
        # Create question text
        question_text = q['ai_text']

        # Use example response as expected answer, or extract verb
        expected_answer = q.get('example_response', '')
        if not expected_answer and q.get('verb'):
            expected_answer = q['verb']

        # Provide a default if still empty
        if not expected_answer:
            expected_answer = "[Student should provide complete sentence]"

        questions.append(Question(
            id=i + 1,
            text=question_text,
            expected_answer=expected_answer,
            topic=template.title,
            difficulty="medium"  # Default, can be adjusted
        ))

    return questions


def load_conversation_templates(file_path: str = None) -> Dict[str, ConversationTemplate]:
    """
    Load all conversation templates from file

    Returns dict mapping template title to ConversationTemplate
    """
    if file_path is None:
        # Default path - adjust as needed
        import os
        file_path = os.path.join(os.path.dirname(__file__), '..', 'question_templates.txt')

    templates = parse_question_file(file_path)

    return {template.title: template for template in templates}
