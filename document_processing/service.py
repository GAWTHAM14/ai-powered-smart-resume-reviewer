"""Single-document processing service.

Processes exactly one resume document per invocation in memory, coordinating
input validation and text extraction while upholding strict privacy logging rules.
"""

import logging
from typing import Optional

from document_processing.config import DEFAULT_DOC_CONFIG, DocumentProcessingConfig
from document_processing.enums import ExtractionStatus
from document_processing.extractor import DocumentExtractor
from document_processing.models import DocumentInput, ExtractedDocument
from document_processing.validator import DocumentValidator

logger = logging.getLogger(__name__)


class DocumentProcessingService:
    """Service responsible for processing a single candidate resume document in memory.

    This service is strictly stateless, processes exactly one resume per call,
    and never creates temporary files or accesses the disk directly.
    """

    def __init__(
        self,
        config: Optional[DocumentProcessingConfig] = None,
        validator: Optional[DocumentValidator] = None,
        extractor: Optional[DocumentExtractor] = None,
    ) -> None:
        self.config = config or DEFAULT_DOC_CONFIG
        self.validator = validator or DocumentValidator(self.config)
        self.extractor = extractor or DocumentExtractor(self.config)

    def process_document(self, document_input: DocumentInput) -> ExtractedDocument:
        """Process a single in-memory resume document.

        Args:
            document_input: Pydantic input containing file_name, content bytes, and metadata.

        Returns:
            ExtractedDocument with status=EXTRACTED and cleaned text.

        Raises:
            DocumentValidationError: If file fails extension, emptiness, or size validation.
            DocumentExtractionError: If PDF/TXT extraction fails or OCR is required.
        """
        content_length = len(document_input.content)

        # Safe logging: Log only file metadata - NEVER log document text or candidate content (BR-1.5, NFR-S3)
        logger.info(
            "Processing resume document. file_name=%s byte_size=%d content_type=%s",
            document_input.file_name,
            content_length,
            document_input.content_type,
        )

        # 1. Structural & file-level validation
        doc_type = self.validator.validate_document_input(document_input)

        # 2. In-memory text extraction
        text, page_count = self.extractor.extract(
            content=document_input.content,
            document_type=doc_type,
        )

        char_count = len(text)
        logger.info(
            "Resume text successfully extracted. file_name=%s type=%s chars=%d pages=%s status=%s",
            document_input.file_name,
            doc_type.value,
            char_count,
            page_count,
            ExtractionStatus.EXTRACTED.value,
        )

        return ExtractedDocument(
            file_name=document_input.file_name,
            document_type=doc_type,
            status=ExtractionStatus.EXTRACTED,
            text=text,
            character_count=char_count,
            page_count=page_count,
            warnings=[],
        )
