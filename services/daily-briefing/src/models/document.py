"""Document data models."""

from datetime import datetime
from enum import Enum
from typing import Dict, Optional
from pydantic import BaseModel


class DocumentSource(str, Enum):
    """Document source enumeration."""

    LOCAL = "local"
    EMAIL_ATTACHMENT = "email_attachment"
    SLACK_UPLOAD = "slack_upload"
    SHARED_LINK = "shared_link"
    DRIVE = "drive"
    DROPBOX = "dropbox"


class Document(BaseModel):
    """Document model."""

    id: Optional[str] = None
    document_id: str
    user_id: str
    source: DocumentSource
    source_reference: Optional[str] = None
    activity_id: Optional[str] = None
    filename: str
    file_type: str
    file_extension: Optional[str] = None
    file_size_bytes: int = 0
    storage_path: Optional[str] = None
    content_text: Optional[str] = None
    status: str = "pending"
    metadata: Dict = {}
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DocumentCreate(BaseModel):
    """Document creation model."""

    document_id: str
    user_id: str
    source: DocumentSource
    source_reference: Optional[str] = None
    activity_id: Optional[str] = None
    filename: str
    file_type: str
    file_extension: Optional[str] = None
    file_size_bytes: int = 0
    storage_path: Optional[str] = None
    content_text: Optional[str] = None
    metadata: Dict = {}
