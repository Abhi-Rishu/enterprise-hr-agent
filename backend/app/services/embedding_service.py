import logging
import math

from collections.abc import Sequence

from google import genai
from google.genai import types

from backend.app.core.config import settings

from backend.app.models.document import (
    EMBEDDING_DIMENSIONS,
)


logger = logging.getLogger(__name__)


MAX_EMBEDDING_TEXT_LENGTH = 4000
MAX_DOCUMENT_TITLE_LENGTH = 255


class EmbeddingServiceError(RuntimeError):

    """Raised when embedding generation fails."""


class EmbeddingService:

    @property
    def model_name(self) -> str:

        return settings.embedding_model

    @property
    def model_key(self) -> str:

        return (
            f"{self.model_name}:"
            f"{EMBEDDING_DIMENSIONS}:qa-v1"
        )

    @staticmethod
    def validate_text(text: str) -> str:

        if not isinstance(text, str):

            raise ValueError(
                "Embedding text must be a string."
            )

        text = text.strip()

        if not text:

            raise ValueError(
                "Embedding text cannot be empty."
            )

        if len(text) > MAX_EMBEDDING_TEXT_LENGTH:

            raise ValueError(
                "Embedding text exceeds the allowed length."
            )

        return text

    @staticmethod
    def normalize_vector(
        values: Sequence[float] | None,
    ) -> list[float]:

        if (
            values is None
            or len(values) != EMBEDDING_DIMENSIONS
        ):

            raise EmbeddingServiceError(
                "Invalid embedding dimensions."
            )

        vector = [
            float(value)
            for value in values
        ]

        if not all(
            math.isfinite(value)
            for value in vector
        ):

            raise EmbeddingServiceError(
                "Embedding contains invalid values."
            )

        norm = math.hypot(*vector)

        if (
            not math.isfinite(norm)
            or norm == 0
        ):

            raise EmbeddingServiceError(
                "Invalid embedding vector norm."
            )

        return [
            value / norm
            for value in vector
        ]

    def format_document(
        self,
        title: str,
        content: str,
    ) -> str:

        title = title.strip()

        if not title:

            raise ValueError(
                "Document title cannot be empty."
            )

        if len(title) > MAX_DOCUMENT_TITLE_LENGTH:

            raise ValueError(
                "Document title exceeds the allowed length."
            )

        content = self.validate_text(content)

        return (
            f"title: {title} | text: {content}"
        )

    def format_query(
        self,
        query: str,
    ) -> str:

        query = self.validate_text(query)

        return (
            "task: question answering | "
            f"query: {query}"
        )

    def _embed(
        self,
        formatted_inputs: list[str],
    ) -> list[list[float]]:

        if not formatted_inputs:

            return []

        if (
            settings.google_api_key is None
            or not settings.google_api_key.get_secret_value()
        ):

            raise EmbeddingServiceError(
                "Google API key is not configured."
            )

        output_vectors = []

        batch_size = settings.embedding_batch_size

        try:

            with genai.Client(
                api_key=(
                    settings.google_api_key
                    .get_secret_value()
                ),
                vertexai=False,
                http_options=types.HttpOptions(
                    timeout=settings.gemini_timeout * 1000,
                ),
            ) as client:

                for start in range(
                    0,
                    len(formatted_inputs),
                    batch_size,
                ):

                    batch = formatted_inputs[
                        start:start + batch_size
                    ]

                    contents = [

                        types.Content(
                            parts=[
                                types.Part.from_text(
                                    text=item
                                )
                            ]
                        )

                        for item in batch
                    ]

                    response = client.models.embed_content(
                        model=self.model_name,
                        contents=contents,
                        config=types.EmbedContentConfig(
                            output_dimensionality=(
                                EMBEDDING_DIMENSIONS
                            ),
                        ),
                    )

                    embeddings = response.embeddings

                    if (
                        embeddings is None
                        or len(embeddings) != len(batch)
                    ):

                        raise EmbeddingServiceError(
                            "Unexpected embedding response count."
                        )

                    for embedding in embeddings:

                        vector = (
                            self.normalize_vector(
                                embedding.values
                            )
                        )

                        output_vectors.append(vector)

            return output_vectors

        except EmbeddingServiceError:

            raise

        except Exception as exc:

            logger.error(
                "Embedding generation failed: %s",
                type(exc).__name__,
            )

            raise EmbeddingServiceError(
                "Unable to generate text embeddings."
            ) from None

    def embed_document(
        self,
        title: str,
        content: str,
    ) -> list[float]:

        formatted = self.format_document(
            title=title,
            content=content,
        )

        return self._embed(
            [formatted]
        )[0]

    def embed_documents(
        self,
        documents: Sequence[
            tuple[str, str]
        ],
    ) -> list[list[float]]:

        formatted_inputs = [

            self.format_document(
                title=title,
                content=content,
            )

            for title, content in documents
        ]

        return self._embed(
            formatted_inputs
        )

    def embed_query(
        self,
        query: str,
    ) -> list[float]:

        formatted = self.format_query(query)

        return self._embed(
            [formatted]
        )[0]


embedding_service = EmbeddingService()