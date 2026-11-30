"""
Documentation & Knowledge Base - Kilo Area 6
Provides automatic documentation generation and knowledge base management.
"""

from .api_docs import APIDocGenerator, get_api_doc_generator
from .generator import DocGenerator, get_doc_generator
from .knowledge_base import KnowledgeBase, get_knowledge_base

__all__ = [
    "APIDocGenerator",
    "DocGenerator",
    "KnowledgeBase",
    "get_api_doc_generator",
    "get_doc_generator",
    "get_knowledge_base",
]