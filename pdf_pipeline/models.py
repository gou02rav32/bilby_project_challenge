from pydantic import BaseModel, Field
from typing import List, Optional, Any, Dict
from datetime import datetime


class DataQuality(BaseModel):
    """
    Model to track data quality, warnings, and completeness.
    Fulfills requirement for data quality scores [cite: 182]
    """
    status: str = Field(default="pending", description="Processing status: pending, success, error")
    completeness_score: float = Field(default=0.0, description="Score from 0.0 to 1.0 indicating field completeness")
    validation_warnings: List[str] = Field(default_factory=list, description="List of non-blocking validation issues")
    error_message: Optional[str] = Field(default=None, description="Critical error message if parsing failed")


class BulkDealRecord(BaseModel):
    """Schema for a single row in a Bulk Deal report [cite: 100-123]"""
    security_name: Optional[str]
    security_code: Optional[str]
    client_name: Optional[str]
    transaction_type: Optional[str]  # e.g., BUY, SELL
    quantity: Optional[int]
    price: Optional[float]
    value: Optional[float]
    transaction_date: Optional[str]  # Keep as string for format flexibility, validated in parser


class BoardMeetingResolution(BaseModel):
    """Schema for a single resolution in a Board Meeting [cite: 145-149]"""
    resolution_number: Optional[str]
    description: str
    status: Optional[str]  # e.g., Approved, Rejected


class BoardMeetingDetails(BaseModel):
    """Schema for the 'details' object in a Board Meeting [cite: 140-152]"""
    meeting_date: Optional[str] = None
    meeting_type: Optional[str] = None
    purpose: Optional[str] = None
    resolutions: List[BoardMeetingResolution] = Field(default_factory=list)


class ShareholdingPatternDetails(BaseModel):
    """Schema for shareholding data (simplified)"""
    category: str
    shareholder_name: str
    shares_held: int
    percentage_of_total: float


class ParsedDocument(BaseModel):
    """
    Flexible JSON schema that accommodates all document types.
    This is the final output object for each processed document.
    """
    doc_type: str = Field(description="Detected document type (e.g., bulk_deal, board_meeting)")
    source_url: str = Field(description="The original URL of the PDF document")
    extraction_timestamp: datetime = Field(default_factory=datetime.utcnow)

    # Metadata extracted from text [cite: 105, 133]
    metadata: Dict[str, Any] = Field(default_factory=dict,
                                     description="Common metadata like company, report_date, exchange")

    # Type-specific structured data
    report_data: Optional[Dict[str, Any]] = Field(default=None, description="Structured data specific to the doc_type")

    # Raw context for search
    full_text_context: Optional[str] = Field(default=None,
                                             description="Full raw text content for semantic search indexing")

    # Data quality assessment
    data_quality: DataQuality = Field(default_factory=DataQuality)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() + "Z"
        }