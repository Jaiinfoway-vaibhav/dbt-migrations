"""Custom exceptions for agent factory."""


class ClarificationNeededError(Exception):
    """Raised when the LLM needs clarification before generating a plan."""
    
    def __init__(self, message: str, questions: list, context_summary: str = None):
        self.message = message
        self.questions = questions
        self.context_summary = context_summary
        super().__init__(self.message)

