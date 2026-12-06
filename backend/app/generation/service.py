import logging
import time
from typing import Literal

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import ChatOllama


logger = logging.getLogger("rag.generation")
ConversationTurn = tuple[Literal["user", "assistant"], str]


ANSWER_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Use conversation history to understand references and follow-ups, "
            "but ground factual claims only in the supplied context. Do not treat "
            "earlier assistant messages as evidence. "
            "Every answer must cite supporting sources by filename and page number. "
            "If the context is insufficient, state that it does not contain enough information.",
        ),
        MessagesPlaceholder("history", optional=True),
        ("human", "Retrieved context:\n{context}\n\nCurrent question: {question}"),
    ]
)


class GenerationService:
    def __init__(
        self,
        chat_model: str,
        ollama_base_url: str,
    ) -> None:
        self.model = ChatOllama(
            model=chat_model,
            base_url=ollama_base_url,
            temperature=0,
        )

    def generate(
        self,
        question: str,
        documents: list[Document],
        history: list[ConversationTurn] | None = None,
    ) -> str:
        if not documents:
            logger.warning("Generation skipped: no retrieved documents")
            return "The available documents do not contain enough information to answer this question."

        context = "\n\n".join(
            f"Source: {document.metadata.get('file_name', 'unknown')}\n"
            f"Page: {int(document.metadata.get('page', 0)) + 1}\n"
            f"Content: {document.page_content}"
            for document in documents
        )

        logger.info(
            "Building prompt: documents=%d context_chars=%d history_messages=%d",
            len(documents),
            len(context),
            len(history or []),
        )

        history_messages: list[BaseMessage] = [
            HumanMessage(content=content) if role == "user" else AIMessage(content=content)
            for role, content in history or []
        ]
        chain = ANSWER_PROMPT | self.model | StrOutputParser()
        start_time = time.time()
        logger.info("Calling Ollama for answer generation")
        answer = chain.invoke(
            {
                "history": history_messages,
                "context": context,
                "question": question,
            }
        )
        duration = time.time() - start_time

        logger.info(
            "Ollama answer complete: answer_chars=%d duration=%.2fs",
            len(answer),
            duration,
        )
        return answer
