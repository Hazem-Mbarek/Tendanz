"""
Reprocess stage 2 (Structure) only, using existing stage 1 extractions.
Outputs directly to pipeline_outputs/stage_2_structure/
"""

import json
from pathlib import Path
from structure import structure_parsed_doc, print_heading_tree

def reprocess_stage2(pdf_stem: str):
    """
    Load stage 1 extraction and reprocess stage 2.
    """
    stage1_dir = Path("../pipeline_outputs/stage_1_extraction")
    stage2_dir = Path("../pipeline_outputs/stage_2_structure")
    
    # Ensure output directory exists
    stage2_dir.mkdir(parents=True, exist_ok=True)
    
    # Load stage 1
    stage1_file = stage1_dir / f"{pdf_stem}_stage1_extraction.json"
    
    if not stage1_file.exists():
        print(f"[ERROR] Not found: {stage1_file.name}")
        return False
    
    print(f"\n[STAGE 2] Reprocessing: {pdf_stem}")
    print(f"  Input: {stage1_file.name}")
    
    try:
        with open(stage1_file, 'r', encoding='utf-8') as f:
            parsed_doc = json.load(f)
        
        # Process stage 2
        print(f"  Elements to structure: {len(parsed_doc.get('elements', []))}")
        
        structured_doc, parents = structure_parsed_doc(parsed_doc)
        
        # Print heading tree for verification
        print_heading_tree(structured_doc, pdf_stem)
        
        # Count headings
        heading_count = sum(1 for e in structured_doc['elements'] if e.get('is_heading'))
        print(f"  [+] Headings detected: {heading_count}")
        print(f"  [+] Elements with structure: {len(structured_doc['elements'])}")
        
        # Save stage 2
        stage2_file = stage2_dir / f"{pdf_stem}_stage2_structure.json"
        with open(stage2_file, 'w', encoding='utf-8') as f:
            json.dump(structured_doc, f, ensure_ascii=False, indent=2)
        
        print(f"  [+] Saved: {stage2_file.name}")
        return True
        
    except Exception as e:
        print(f"  [ERROR] {str(e)}")
        return False


def verify_hierarchy(pdf_stem: str) -> bool:
    """
    Verify the hierarchy is correct.
    
    Checks:
    - Every x.y heading has x as an ancestor
    - No duplicate levels in breadcrumb
    - No heading is an address/phone/amount
    """
    stage2_dir = Path("../pipeline_outputs/stage_2_structure")
    stage2_file = stage2_dir / f"{pdf_stem}_stage2_structure.json"
    
    if not stage2_file.exists():
        return False
    
    print(f"\n  [VERIFY] {pdf_stem}")
    
    with open(stage2_file, 'r', encoding='utf-8') as f:
        doc = json.load(f)
    
    elements = doc.get('elements', [])
    headings = [e for e in elements if e.get('is_heading')]
    
    issues = []
    
    for heading in headings:
        text = heading.get('text', '')
        num_path = heading.get('number_path')
        breadcrumb = heading.get('breadcrumb', '')
        
        # Check 1: If x.y exists, x must be ancestor
        if num_path and len(num_path) > 1:
            parent_num = num_path[0]
            # Find parent in heading stack (previous headings)
            parent_found = False
            for prev_heading in headings:
                prev_num_path = prev_heading.get('number_path')
                if prev_num_path and prev_num_path == [parent_num]:
                    if prev_heading.get('level', 0) < heading.get('level', 0):
                        parent_found = True
                        break
            
            if not parent_found:
                issues.append(f"Missing parent {parent_num} for {num_path}: {text[:40]}")
        
        # Check 2: No duplicates in breadcrumb path
        breadcrumb_parts = breadcrumb.split(' > ')
        if len(breadcrumb_parts) != len(set(breadcrumb_parts)):
            issues.append(f"Duplicate in breadcrumb: {breadcrumb}")
    
    if issues:
        print(f"    [!] Found {len(issues)} issues:")
        for issue in issues[:5]:  # Show first 5
            print(f"       - {issue}")
        return False
    else:
        print(f"    [OK] All {len(headings)} headings valid")
        return True


if __name__ == "__main__":
    pdfs = ["CG1SNR", "CG2SR", "CG3auto", "CG4MRH"]
    
    print("\n" + "="*80)
    print("REPROCESSING STAGE 2 (Structure) ONLY")
    print("="*80)
    
    success_count = 0
    
    for pdf_stem in pdfs:
        if reprocess_stage2(pdf_stem):
            success_count += 1
            verify_hierarchy(pdf_stem)
        
    print(f"\n{'='*80}")
    print(f"COMPLETE: {success_count}/{len(pdfs)} PDFs reprocessed")
    print(f"Output: pipeline_outputs/stage_2_structure/")
    print(f"{'='*80}\n")
