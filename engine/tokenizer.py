from __future__ import annotations

"""Tokenizer and date-token patterns used by the lightweight retriever."""

import re

# Config for tokenization

# Token regex: 
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_'-]*", re.IGNORECASE)
DATE_RE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
MONTH_DAY_RE = re.compile(
    r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
    r"sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?\b",
    re.IGNORECASE,
)
# Dict of months strs -> month ints
MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
# Define the "end" of a token
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "for", "from", "how", "i",
    "in", "is", "it", "of", "on", "or", "our", "that", "the", "this", "to", "was", "we", "what",
    "when", "who", "with", "would", "you", "your", "conversation", "entail", "entailed",
}


def tokenize(text: str) -> list[str]:
    """
        Returns a structure like:
    """
    return [t.lower() for t in TOKEN_RE.findall(text) if t.lower() not in STOPWORDS]
