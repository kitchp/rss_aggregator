# QA Sponsorship Tool

A utility script for analyzing HTML email content to locate and extract link information from emails stored in the RSS Aggregator system.

## Overview

This tool is designed to help QA teams analyze email content by:
- Extracting HTML content from emails based on subject lines
- Locating specific links within email HTML using exact URLs or partial matches
- Generating CSS-like paths to help identify link positions in email templates
- Providing detailed information about link elements including attributes and text content
- **QA Verification**: Validates CSS paths by re-extracting links to ensure accuracy

## Features

- **Email Content Extraction**: Decodes base64-encoded email HTML content from Gmail API format
- **Link Discovery**: Finds anchor tags in HTML with flexible matching options
- **CSS Path Generation**: Creates CSS selector paths to locate elements in email templates
- **QA Verification**: Validates generated CSS paths by re-extracting links to ensure accuracy
- **Multiple Format Support**: Handles both HTML and plain text email formats
- **Error Handling**: Graceful handling of malformed email structures

## Dependencies

```bash
pip install pandas beautifulsoup4
```

Required packages:
- `pandas`: Data manipulation and CSV handling
- `beautifulsoup4`: HTML parsing and element extraction
- `json`: JSON file processing (built-in)
- `base64`: Base64 decoding (built-in)
- `argparse`: Command-line argument parsing (built-in)

## Usage

### Command Line Interface

```bash
python qa_sponsorship.py --subject "Email Subject" [--target_href "full_url"] [--href_contains "partial_url"]
```

### Arguments

- `--subject` (required): Exact subject line of the email to analyze
- `--target_href` (optional): Complete URL to search for exact matches
- `--href_contains` (optional): Substring to search within href attributes

### Examples

**Find all links in an email:**
```bash
python qa_sponsorship.py --subject "Weekly Newsletter - July 15"
```

**Find a specific link by exact URL:**
```bash
python qa_sponsorship.py --subject "Promotional Email" --target_href "https://example.com/special-offer"
```

**Find links containing a domain:**
```bash
python qa_sponsorship.py --subject "Newsletter" --href_contains "amazon.com"
```

## Output Format

The tool outputs detailed information for each matching link:

```
Result 1:
PATH: html > body > table:nth-of-type(1) > tbody > tr:nth-of-type(1) > td:nth-of-type(1) > a:nth-of-type(1)
ELEMENT ATTRIBUTES: {'href': 'https://example.com', 'target': '_blank', 'style': 'color: blue;'}
LINK TEXT: Click here
EXTRACTED LINK AT PATH: https://example.com
----------------------------------------
```

### Output Fields

- **PATH**: CSS-like selector path to locate the element in the HTML structure
- **ELEMENT ATTRIBUTES**: Dictionary of all attributes on the anchor tag
- **LINK TEXT**: The visible text content of the link
- **EXTRACTED LINK AT PATH**: Verification that the CSS path correctly extracts the href attribute

## File Structure

The tool expects the following file structure:
```
QA/
├── qa_sponsorship.py
└── README.md

emails/
└── complete_emails.json  # Gmail API email data
```

## Functions

### `get_html_by_subject(subject_query)`

Extracts HTML content from emails matching the exact subject line.

**Parameters:**
- `subject_query` (str): Exact email subject to search for

**Returns:**
- `list`: List of decoded HTML strings

### `find_link_position(html, target_href=None, href_contains=None)`

Locates anchor tags in HTML and generates CSS paths.

**Parameters:**
- `html` (str): HTML content to analyze
- `target_href` (str, optional): Exact URL to match
- `href_contains` (str, optional): Substring to search in href

**Returns:**
- `list`: List of dictionaries with 'path' and 'element' keys

### `get_link_from_path(soup, css_path)`

Validates CSS paths by re-extracting links from the HTML structure.

**Parameters:**
- `soup` (BeautifulSoup): Parsed HTML object
- `css_path` (str): CSS selector path to test

**Returns:**
- `str` or `None`: The href attribute if found, None otherwise

## Error Handling

- **Exit Code 1**: No emails found with the specified subject
- **Exit Code 2**: No links found matching the search criteria
- **Graceful Decoding**: Handles encoding errors in email content

## Use Cases

1. **Email Template QA**: Verify link placement and functionality in email campaigns
2. **Sponsorship Tracking**: Locate sponsor links in newsletter content
3. **Content Analysis**: Analyze link distribution and patterns in email content
4. **Debugging**: Troubleshoot email rendering issues by examining HTML structure
5. **Path Validation**: Ensure CSS selectors are accurate for automated testing

## Notes

- The tool processes the first email found when multiple emails have the same subject
- CSS paths are generated using nth-of-type selectors for precise element identification
- Base64 decoding handles both URL-safe and standard base64 encoding
- The tool supports both multipart and single-part email formats
- The QA verification step ensures CSS paths are accurate and can be used for automated testing
- File path uses relative path `../emails/complete_emails.json` for cross-directory access 