"""
Documentation & Knowledge Base - Kilo Area 6
Provides automatic documentation generation and knowledge base management.
"""

from .generator import DocGenerator, get_doc_generator
from .api_docs import APIDocGenerator, get_api_doc_generator
from .knowledge_base import KnowledgeBase, get_knowledge_base

__all__ = [
    "DocGenerator",
    "get_doc_generator",
    "APIDocGenerator",
    "get_api_doc_generator",
    "KnowledgeBase",
    "get_knowledge_base",
]