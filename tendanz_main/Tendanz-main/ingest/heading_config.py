"""
Heading hierarchy configuration.
All vocabulary, limits and patterns in one place.
Editable without touching code logic.
"""

# Case-insensitive keywords for heading detection
TOP_LEVEL_KEYWORDS = ['titre', 'chapitre']
SECTION_KEYWORDS = ['article']

# Patterns for detecting table of contents (document_index)
TOC_KEYWORDS = ['table des matières', 'sommaire', 'contents', 'index', 'table of contents']

# Patterns for tagging (case-insensitive, . covers both apostrophe styles)
EXCLUSION_PATTERNS = [
    r'exclu',
    r'ne s.applique(nt)? pas',
    r'ne s.exercent? pas',
    r'ne couvre(nt)? pas',
]

DEFINITION_PATTERNS = [
    r'défin',
]

# Maximum nesting depth
MAX_DEPTH = 6

# Patterns for addresses, phone numbers, amounts (body text even if marked section_header)
POSTCODE_PATTERN = r'^\d{5}\s+[A-Z]'  # e.g., 75441 Paris
PHONE_PATTERN = r'^(?:\+?\d{1,3}[-.\s]?)?\d{2,4}[-.\s]?\d{2,4}[-.\s]?\d{2,4}'  # Phone
CURRENCY_PATTERN = r'^\d+(?:[.,]\d+)?\s*(?:euros?|€)'  # e.g., 650 euros

# Bare number separator patterns (space after separator is optional)
BARE_NUMBER_SEPARATORS = ['.', '-']  # Matches "1." or "1 -" or "1-"

# Address line patterns (line starts with address indicator)
ADDRESS_LINE_PATTERNS = [
    r'^\d+\s+(?:rue|avenue|boulevard|place|court|square|route)',
    r'^\d+\s+[A-Z]',  # Number followed by letter (postcode city)
    r'^(?:Tel|Phone|Fax|Email|www)',
    r'^\d{1,4}\s+(?:bis|ter|quater)',  # Address suffixes
]

