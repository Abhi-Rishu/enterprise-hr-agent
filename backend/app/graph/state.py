
from typing import TypedDict

from backend.app.schemas.ai import IntentClassification
from backend.app.schemas.supervisor import SupervisorResponse


class SupervisorState(TypedDict, total=False):
    """
    Shared state for a single supervisor execution.
    """

    query: str

    classification: IntentClassification

    response: SupervisorResponse
