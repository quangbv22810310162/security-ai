from assistant.prompt_builder import PromptBuilder
from assistant.llm.llm_factory import LLMFactory


class InvestigationAssistant:

    def __init__(self):
        self.prompt_builder = PromptBuilder()
        self.llm_client = LLMFactory.create()

    def answer(self, question, context):
        if not context.get("available"):
            return (
                "Chưa có dữ liệu giám sát an ninh. "
                "Vui lòng mở bảng điều khiển trước."
            )

        prompt = self.prompt_builder.build(
            question,
            context
        )

        return self.llm_client.generate(prompt)
