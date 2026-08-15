class DocumentNotFoundError(Exception):
    def __init__(self, document_id: str):
        self.document_id = document_id
        super().__init__(f"Document {document_id} not found")


class DuplicateDocumentError(Exception):
    def __init__(self, title: str):
        super().__init__(f"A document with title '{title}' already exists")


class AIServiceError(Exception):
    """Raised when AI provider fails after retries. Caller should fall back."""
    pass


class EmptyDocumentError(Exception):
    pass
