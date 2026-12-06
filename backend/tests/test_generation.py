from langchain_core.messages import AIMessage, HumanMessage

from app.generation.service import ANSWER_PROMPT


def test_answer_prompt_includes_history_before_current_question() -> None:
    messages = ANSWER_PROMPT.format_messages(
        history=[
            HumanMessage(content="What is the paper's main finding?"),
            AIMessage(content="It reports a measurable improvement."),
        ],
        context="A retrieved paper passage.",
        question="Can you explain that further?",
    )

    assert [message.type for message in messages] == [
        "system",
        "human",
        "ai",
        "human",
    ]
    assert messages[-2].content == "It reports a measurable improvement."
    assert messages[-1].content.endswith("Current question: Can you explain that further?")
