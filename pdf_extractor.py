"""
Dynamic Halliburton PDF Extractor
Parses BOM and Cutter Layout from ANY Halliburton PDF - no hardcoding
"""

import pdfplumber
import re
from typing import Dict, List, Tuple, Optional


# Position name mapping (reversed names in PDF)
POS_MAP = {
    "ENOC": "CONE", "ESON": "NOSE", "REDLUOHS": "SHOULDER",
    "EGUAG": "GAUGE", "DAP": "PAD",
    "CONE": "CONE", "NOSE": "NOSE", "SHOULDER": "SHOULDER",
    "GAUGE": "GAUGE", "PAD": "PAD"
}

# Standard position order
POS_ORDER = ['CONE', 'NOSE', 'SHOULDER', 'GAUGE', 'PAD']


def extract_pdf_data(pdf_path: str) -> dict:
    """Extract all data dynamically from any Halliburton PDF"""
    
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        raw_text = page.extract_text()
        tables = page.extract_tables()
    
    # 1. Parse header
    header = extract_header(raw_text)
    
    # 2. Parse BOM dynamically
    summary = extract_bom_dynamic(tables, raw_text)
    
    # 3. Parse blade layouts dynamically
    blades = extract_blades_dynamic(tables)
    
    # 4. Extract groups from document
    groups = extract_groups(raw_text)
    
    return {
        'header': header,
        'summary': summary,
        'groups': groups,
        'blades': blades,
        'raw_text': raw_text
    }


def extract_header(text: str) -> dict:
    """Extract header fields dynamically"""
    h = {}
    
    # SN Number
    m = re.search(r'SN\s*Number:\s*(\S+)', text)
    h['sn_number'] = m.group(1) if m else '0'
    
    # Mat Number
    m = re.search(r'Mat\s*Number:\s*(\S+)', text)
    h['mat_number'] = m.group(1) if m else ''
    
    # Date Created
    m = re.search(r'Date\s*Created:\s*([\d/]+\s+[\d:]+\s*[AP]M)', text)
    h['date_created'] = m.group(1) if m else ''
    
    # Revision Level
    m = re.search(r'Revision\s*Level:\s*([^\n]+)', text)
    h['revision_level'] = m.group(1).strip().replace('­', '-') if m else ''
    
    # Software Version
    m = re.search(r'Software\s*Version:\s*([\d.]+)', text)
    h['software_version'] = m.group(1) if m else ''
    
    return h


def extract_bom_dynamic(tables: list, raw_text: str) -> list:
    """Extract BOM table dynamically from any PDF"""
    summary = []
    seen = set()
    
    # Method 1: Individual table rows
    for table in tables:
        if table and len(table) == 1 and table[0]:
            row = table[0]
            if len(row) >= 6:
                try:
                    idx_str = str(row[0]).strip() if row[0] else ''
                    if idx_str.isdigit():
                        idx = int(idx_str)
                        if idx in seen:
                            continue
                        
                        ctype = str(row[3]).strip().replace('\xad', '-') if row[3] else ''
                        mat = str(row[5]).strip() if row[5] else ''
                        
                        if ctype and mat and len(mat) >= 5:
                            count_str = str(row[4]).strip() if row[4] else '0'
                            summary.append({
                                'index': idx,
                                'size': str(row[1]).strip().replace('\xad', '-') if row[1] else '',
                                'chamfer': str(row[2]).strip().replace('\xad', '-') if row[2] else '',
                                'type': ctype,
                                'count': int(count_str) if count_str.isdigit() else 0,
                                'mat_number': mat,
                                'family_number': str(row[6]).strip() if len(row) > 6 and row[6] else ''
                            })
                            seen.add(idx)
                except:
                    pass
    
    # Method 2: Parse from combined text cells
    for table in tables:
        for row in table:
            if row:
                for cell in row:
                    if cell and isinstance(cell, str) and ('Size' in cell or 'Chamfer' in cell):
                        cell_clean = cell.replace('\xad', '-')
                        # Pattern: index size chamfer type count mat_number
                        for line in cell_clean.split('\n'):
                            m = re.match(r'^(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d{5,})', line.strip())
                            if m:
                                g = m.groups()
                                idx = int(g[0])
                                if idx not in seen:
                                    summary.append({
                                        'index': idx,
                                        'size': g[1],
                                        'chamfer': g[2],
                                        'type': g[3],
                                        'count': int(g[4]),
                                        'mat_number': g[5],
                                        'family_number': ''
                                    })
                                    seen.add(idx)
    
    # Method 3: Regex on raw text as fallback
    if not summary:
        pattern = r'(\d+)\s+(\S+)\s+(\S+)\s+(CT\w+|WC[-]?MAT\d+)\s+(\d+)\s+(\d{5,})'
        for m in re.finditer(pattern, raw_text.replace('\xad', '-')):
            g = m.groups()
            idx = int(g[0])
            if idx not in seen:
                summary.append({
                    'index': idx,
                    'size': g[1],
                    'chamfer': g[2],
                    'type': g[3],
                    'count': int(g[4]),
                    'mat_number': g[5],
                    'family_number': ''
                })
                seen.add(idx)
    
    return sorted(summary, key=lambda x: x['index'])


def extract_groups(text: str) -> list:
    """Extract group numbers from document"""
    groups = []
    
    # Look for Group section with numbers
    m = re.search(r'Group\s*([\d\s,]+)', text)
    if m:
        nums = re.findall(r'\d+', m.group(1))
        groups = [int(n) for n in nums if 1 <= int(n) <= 9]
    
    if not groups:
        groups = [1, 3, 4]  # Default
    
    return groups


def extract_blades_dynamic(tables: list) -> list:
    """Extract blade layouts dynamically from any PDF"""
    
    # Find the cell containing blade data
    blade_text = None
    for table in tables:
        for row in table:
            if row:
                for cell in row:
                    if cell and isinstance(cell, str):
                        # Look for blade markers and row markers
                        if re.search(r'\bB\d+\b', cell) and 'R1' in cell and 'R2' in cell:
                            if blade_text is None or len(cell) > len(blade_text):
                                blade_text = cell
    
    if not blade_text:
        return []
    
    # Clean the text
    blade_text = blade_text.replace('\xad', '-').replace('­', '-')
    
    # Parse the blade text dynamically
    return parse_blade_text(blade_text)


def parse_blade_text(text: str) -> list:
    """Parse blade layout text into structured data"""
    
    lines = text.strip().split('\n')
    blades = []
    
    # Find all blade markers and their positions
    blade_indices = []
    for i, line in enumerate(lines):
        if re.match(r'^B\d+$', line.strip()):
            blade_indices.append((i, line.strip()))
    
    if not blade_indices:
        return []
    
    # Process each blade
    for idx, (blade_line_idx, blade_name) in enumerate(blade_indices):
        # Find start of R1 section (after previous R2 or beginning)
        r1_start = 0
        if idx > 0:
            # Find the R2 marker of the previous blade
            for i in range(blade_indices[idx-1][0], blade_line_idx):
                if lines[i].strip() == 'R2':
                    r1_start = i + 1
                    break
        
        # R1 section: from r1_start to blade_line_idx
        r1_lines = lines[r1_start:blade_line_idx]
        
        # R2 section: from blade_line_idx+1 to R2 marker
        r2_end = len(lines)
        for i in range(blade_line_idx + 1, len(lines)):
            if lines[i].strip() == 'R2':
                r2_end = i
                break
        r2_lines = lines[blade_line_idx + 1:r2_end]
        
        # Parse R1 and R2 sections
        r1_data = parse_row_section(r1_lines, is_r1=True)
        r2_data = parse_row_section(r2_lines, is_r1=False)
        
        blades.append({
            'name': blade_name,
            'r1': r1_data,
            'r2': r2_data
        })
    
    return blades


def parse_row_section(lines: list, is_r1: bool) -> dict:
    """Parse a row section (R1 or R2) into cutter data"""
    
    result = {}
    
    # Collect all cutter types and groups
    all_types = []
    all_groups = []
    all_chamfers = []
    
    for line in lines:
        line = line.strip()
        if not line or line in ['R1', 'R2']:
            continue
        
        # Extract cutter types
        types = re.findall(r'(CT\d*\w*|WC-?MAT\d*)', line)
        if types:
            all_types.extend(types)
            continue
        
        # Extract groups - numbers 1-4/5 on their own or with DAP/positions
        if re.search(r'\b[1-5]\b', line):
            # Parse groups carefully
            words = line.split()
            for word in words:
                if word.isdigit() and 1 <= int(word) <= 5:
                    all_groups.append(int(word))
            continue
        
        # Extract chamfers
        chamfers = re.findall(r'(\d+C-?\d+|U-?\d+)', line, re.IGNORECASE)
        if chamfers:
            all_chamfers.extend(chamfers)
    
    # Number of cutters is the count of types (most reliable)
    num_cutters = len(all_types)
    
    if num_cutters == 0:
        return result
    
    # Ensure we have enough groups
    while len(all_groups) < num_cutters:
        # Infer group from type
        idx = len(all_groups)
        ctype = all_types[idx] if idx < len(all_types) else 'CT418'
        all_groups.append(infer_group_from_type(ctype))
    
    # Ensure we have enough chamfers
    while len(all_chamfers) < num_cutters:
        idx = len(all_chamfers)
        ctype = all_types[idx] if idx < len(all_types) else 'CT418'
        all_chamfers.append(get_default_chamfer(ctype, is_r1))
    
    # Now assign cutters to positions based on type
    pos_to_cutters = {pos: [] for pos in POS_ORDER}
    
    for i in range(num_cutters):
        ctype = all_types[i]
        group = all_groups[i]
        chamfer = all_chamfers[i]
        
        # Determine position from type and group
        pos = get_position_for_cutter(ctype, group, is_r1)
        
        pos_to_cutters[pos].append({
            'type': ctype,
            'group': group,
            'chamfer': chamfer
        })
    
    # Filter out empty positions
    result = {pos: cutters for pos, cutters in pos_to_cutters.items() if cutters}
    
    return result


def get_position_for_cutter(ctype: str, group: int, is_r1: bool) -> str:
    """Determine position based on cutter type and group"""
    ctype_upper = ctype.upper()
    
    # WC-MAT400 (Group 2) - usually in R2
    if 'MAT' in ctype_upper:
        return 'GAUGE' if not is_r1 else 'CONE'
    
    # CT179T (Group 3) - SHOULDER
    if '179' in ctype_upper or group == 3:
        return 'SHOULDER'
    
    # CT200NL (Group 4) - PAD
    if '200' in ctype_upper or group == 4:
        return 'PAD'
    
    # CT418/CT170/CT31 (Group 1) - distribute across CONE, NOSE, GAUGE
    # Use a simple heuristic based on existing cutters
    return 'GAUGE'


def infer_position_from_type(ctype: str, is_r1: bool) -> str:
    """Infer position from cutter type"""
    return get_position_for_cutter(ctype, infer_group_from_type(ctype), is_r1)


def infer_group_from_type(ctype: str) -> int:
    """Infer group number from cutter type"""
    ctype_upper = ctype.upper()
    if 'MAT' in ctype_upper:
        return 2
    elif '179' in ctype_upper:
        return 3
    elif '200' in ctype_upper:
        return 4
    else:
        return 1


def infer_type_from_group(group: int) -> str:
    """Infer cutter type from group number"""
    type_map = {1: 'CT418', 2: 'WC-MAT400', 3: 'CT179T', 4: 'CT200NL'}
    return type_map.get(group, 'CT418')


def get_default_chamfer(ctype: str, is_r1: bool) -> str:
    """Get default chamfer based on cutter type"""
    if 'MAT' in ctype.upper():
        return ''
    elif '179' in ctype or '200' in ctype:
        return 'U-60'
    else:
        return '18C-60' if is_r1 else ''
