from assistant.prompt_builder import PromptBuilder
from assistant.llm.llm_factory import LLMFactory


class InvestigationAssistant:

    def __init__(self):
        self.prompt_builder = PromptBuilder()
        self.llm_client = LLMFactory.create()

    def answer(self, question, context):
        if not context.get("available"):
            return "No security state is available yet. Please open the dashboard first."

        prompt = self.prompt_builder.build(
            question,
            context
        )

        return self.llm_client.generate(prompt)