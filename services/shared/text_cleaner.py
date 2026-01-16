"""
Standalone text cleaner utility for removing emojis and special characters.

This utility can be used anywhere in the codebase to clean text before
logging, storing, or processing to avoid encoding issues.
"""

import re
import logging
from typing import Any, Union, Dict, List

logger = logging.getLogger(__name__)


def remove_emojis(text: str) -> str:
    """
    Remove emojis and other Unicode symbols from text.
    
    Args:
        text: Input text that may contain emojis
        
    Returns:
        Text with emojis removed
    """
    if not isinstance(text, str):
        return text
    
    # Comprehensive emoji pattern matching all emoji ranges
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map symbols
        "\U0001F1E0-\U0001F1FF"  # flags (iOS)
        "\U00002702-\U000027B0"  # dingbats
        "\U000024C2-\U0001F251"  # enclosed characters
        "\U0001F900-\U0001F9FF"  # supplemental symbols and pictographs
        "\U0001FA00-\U0001FA6F"  # chess symbols
        "\U0001FA70-\U0001FAFF"  # symbols and pictographs extended-A
        "\U00002600-\U000026FF"  # miscellaneous symbols
        "\U00002700-\U000027BF"  # dingbats
        "]+",
        flags=re.UNICODE
    )
    
    return emoji_pattern.sub('', text)


def sanitize_for_encoding(text: str, encoding: str = 'utf-8') -> str:
    """
    Sanitize text to ensure it can be encoded with the specified encoding.
    
    Args:
        text: Input text
        encoding: Target encoding (default: 'utf-8')
        
    Returns:
        Sanitized text that can be encoded
    """
    if not isinstance(text, str):
        return text
    
    # First remove emojis
    cleaned = remove_emojis(text)
    
    # Try to encode with the target encoding
    try:
        cleaned.encode(encoding)
        return cleaned
    except UnicodeEncodeError:
        # If still can't encode, remove all non-ASCII characters
        if encoding.lower() == 'ascii' or encoding.lower() == 'charmap':
            # For ASCII/charmap, remove all non-ASCII
            return cleaned.encode('ascii', errors='ignore').decode('ascii')
        else:
            # For other encodings, try to replace problematic characters
            return cleaned.encode(encoding, errors='replace').decode(encoding)


def clean_dict_for_mlflow(data: Union[Dict, List, Any]) -> Union[Dict, List, Any]:
    """
    Recursively clean a dictionary or list to remove emojis from all string values.
    
    This is useful for cleaning data before logging to MLflow or other systems
    that may have encoding issues.
    
    Args:
        data: Dictionary, list, or other data structure to clean
        
    Returns:
        Cleaned data structure with emojis removed from all strings
    """
    if isinstance(data, dict):
        return {key: clean_dict_for_mlflow(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [clean_dict_for_mlflow(item) for item in data]
    elif isinstance(data, str):
        return sanitize_for_encoding(data, encoding='utf-8')
    else:
        return data


def clean_text_for_logging(text: str, remove_emojis_flag: bool = True) -> str:
    """
    Clean text for safe logging (removes emojis and ensures encoding compatibility).
    
    Args:
        text: Input text
        remove_emojis_flag: Whether to remove emojis (default: True)
        
    Returns:
        Cleaned text safe for logging
    """
    if not isinstance(text, str):
        return str(text)
    
    if remove_emojis_flag:
        text = remove_emojis(text)
    
    # Ensure it can be encoded as UTF-8 (most loggers use UTF-8)
    try:
        text.encode('utf-8')
        return text
    except UnicodeEncodeError:
        # Fallback to ASCII if UTF-8 fails
        return text.encode('ascii', errors='ignore').decode('ascii')


def clean_log_message(message: str) -> str:
    """
    Clean a log message by removing emojis.
    
    This is a convenience function for cleaning log messages before they're written.
    
    Args:
        message: Log message that may contain emojis
        
    Returns:
        Cleaned log message
    """
    return remove_emojis(message)
