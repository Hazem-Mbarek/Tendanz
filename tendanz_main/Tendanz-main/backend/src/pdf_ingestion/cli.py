#!/usr/bin/env python3
"""
CLI entry point for PDF ingestion pipeline.
Called by backend when files are uploaded.
"""

import sys
import json
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from pdf_ingestion import process_pdf


def main():
    if len(sys.argv) < 2:
        print(json.dumps({
            "success": False,
            "error": "Missing file path argument"
        }))
        sys.exit(1)
    
    file_path = sys.argv[1]
    
    # Process the PDF
    success, result, output_file = process_pdf(file_path)
    
    # Output result as JSON for backend to parse
    output = {
        "success": success,
        "file_id": result.get("file", {}).get("file_id"),
        "document_id": result["documents"][0]["document_id"] if result.get("documents") else None,
        "output_file": output_file,
        "status": result.get("status"),
        "warnings": result.get("warnings", [])
    }
    
    print(json.dumps(output))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
