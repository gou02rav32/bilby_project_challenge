import pytest
from pdf_pipeline.parsers import BoardMeetingParser, BulkDealParser
from pdf_pipeline.models import ParsedDocument, BoardMeetingDetails


#
# NOTE: To run these tests, you would need:
# 1. Sample PDF files (e.g., 'sample_board_meeting.pdf') placed in a 'test_data' folder.
# 2. `pytest` installed (it's in requirements.txt).
# 3. Run `pytest` from the project root directory.
#
# Since I cannot provide the PDF files, these tests show the *structure* of
# how you would write unit tests for your parsers.
#

@pytest.fixture
def sample_board_meeting_pdf():
    # In a real test, you'd load the file bytes
    # with open("tests/test_data/sample_board_meeting.pdf", "rb") as f:
    #     content = f.read()
    # return content

    # For this example, we mock the content as a byte string
    mock_content = b"""
    Some PDF Header
    XYZ 股份有限公司 董事会决议公告
    会议日期：2025年9月20日
    会议目的：审议季度财报
    决议一：批准2025年Q3财报。通过
    """
    return mock_content


@pytest.fixture
def sample_bulk_deal_pdf():
    # This is harder to mock, as it relies on camelot
    # You would need a real PDF file with a table
    # with open("tests/test_data/sample_bulk_deal.pdf", "rb") as f:
    #     content = f.read()
    # return content
    return b"This is a mock PDF for bulk deals"  # This test will fail/be skipped


@pytest.mark.skip(reason="Requires a real PDF and camelot installation")
def test_bulk_deal_parser(sample_bulk_deal_pdf):
    url = "http://example.com/bulk_deal.pdf"
    parser = BulkDealParser(sample_bulk_deal_pdf, url)
    doc = parser.parse()

    assert doc.doc_type == "bulk_deal"
    assert doc.data_quality.status == "success"
    assert len(doc.report_data["records"]) > 0
    assert doc.report_data["records"][0]["security_name"] is not None


def test_board_meeting_parser(sample_board_meeting_pdf):
    url = "http://example.com/board_meeting.pdf"
    parser = BoardMeetingParser(sample_board_meeting_pdf, url)
    doc = parser.parse()

    assert doc.doc_type == "board_meeting"
    assert doc.data_quality.status == "success"

    # Test metadata
    assert doc.metadata["company_name"] == "XYZ 股份有限公司"
    assert doc.metadata["report_date"] == "2025-09-20"

    # Test details
    details = BoardMeetingDetails(**doc.report_data)
    assert details.meeting_date == "2025-09-20"
    assert details.purpose == "审议季度财报"

    # Test resolutions
    assert len(details.resolutions) == 1
    assert details.resolutions[0].resolution_number == "一"
    assert details.resolutions[0].description == "批准2025年Q3财报。"
    assert details.resolutions[0].status == "通过"


def test_parser_error_handling():
    url = "http://example.com/bad.pdf"
    bad_content = b"%PDF-1.4...this is corrupted...%%EOF"
    parser = BoardMeetingParser(bad_content, url)
    doc = parser.parse()

    assert doc.doc_type == "board_meeting"  # It's still this type, but parsing failed
    assert doc.data_quality.status == "error"
    assert doc.data_quality.error_message is not None