import logging
import time

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import ChatOllama


logger = logging.getLogger("rag.generation")


ANSWER_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Answer the user's question using only the supplied context. "
            "Every answer must cite supporting sources by filename and page number. "
            "If the context is insufficient, state that it does not contain enough information.",
        ),
        ("human", "Context:\n{context}\n\nQuestion: {question}"),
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

    def generate(self, question: str, documents: list[Document]) -> str:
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
            "Building prompt: documents=%d context_chars=%d",
            len(documents),
            len(context),
        )

        chain = ANSWER_PROMPT | self.model | StrOutputParser()
        start_time = time.time()
        logger.info("Calling Ollama for answer generation")
        answer = chain.invoke({"context": context, "question": question})
        duration = time.time() - start_time

        logger.info(
            "Ollama answer complete: answer_chars=%d duration=%.2fs",
            len(answer),
            duration,
        )
        return answer
