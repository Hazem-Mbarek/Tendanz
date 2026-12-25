"""
MVP Ingestion Pipeline
parse -> clean -> structure -> chunk

Main entry point: pipeline.ingest(pdf_path, product) -> chunks
"""

from .pipeline import IngestPipeline

__all__ = ["IngestPipeline"]
