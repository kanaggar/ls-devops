"""
Module for useful utility functions used throughout the business logic layer.
"""

import re
import json

def validate_single_doc_file_format(file_format: str) -> None:
    """
    Validates the file format of a single document.
    """
    valid_formats = ['xlsx', 'pdf', 'docx', 'pptx', 'txt']
    if file_format not in valid_formats:
        raise Exception(f"Invalid single document file format, please use one of: {', '.join(valid_formats)}")

def parse_chart_format_from_response(response: str):
    """
    Parses the chart format from the response, using regex.
    
    The regex pattern should match any of:
    {"chart_type": {"columns": ["A", "B", "C",...], "data": [25, 24, 10,...]}}
    where chart_type is one of: line, bar, scatter, area

    After parsing the chart format, it is removed from the response string.
    """
    pattern = r'\{"(?:line|bar|scatter|area)":\s\{"columns": \[.*?\], "data": \[.*?\]\}\}'

    # Find all matches in the response string
    matches = re.findall(pattern, response, re.DOTALL)
    
    # Put the matches in a dictionary
    chart = dict()
    for match in matches:
        chart.update(json.loads(match))
        
        # Remove this format from the response
        response = response.replace(match, "")
    
    return chart, response

EXCEL_MIME_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
