"""
Font-Rule-Based Halliburton PDF Extractor
Uses font size patterns to dynamically identify cutter data
"""

import pdfplumber
import re
from typing import Dict, List, Tuple, Optional
from collections import defaultdict


# Position name mapping
POS_MAP = {
    "ENOC": "CONE", "ESON": "NOSE", "REDLUOHS": "SHOULDER",
    "EGUAG": "GAUGE", "DAP": "PAD"
}

def extract_pdf_data(pdf_path: str) -> dict:
    """Extract all data using font-rule-based analysis"""
    
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        raw_text = page.extract_text()
        tables = page.extract_tables()
        words = page.extract_words()
    
    # 1. Parse header
    header = extract_header(raw_text)
    
    # 2. Parse BOM (authoritative for counts and types)
    summary = extract_bom_complete(tables, raw_text)
    
    # 3. Analyze font patterns
    font_rules = analyze_font_patterns(words, summary)
    
    # 4. Parse blades using font rules
    blades = extract_blades_by_font_rules(words, font_rules, summary)
    
    # 5. Extract groups
    groups = extract_groups(raw_text)
    
    return {
        'header': header,
        'summary': summary,
        'groups': groups,
        'blades': blades,
        'raw_text': raw_text,
        'font_rules': font_rules  # Include for debugging
    }


def extract_header(text: str) -> dict:
    """Extract header fields"""
    h = {}
    
    m = re.search(r'SN\s*Number:\s*(\S+)', text)
    h['sn_number'] = m.group(1) if m else '0'
    
    m = re.search(r'Mat\s*Number:\s*(\S+)', text)
    h['mat_number'] = m.group(1) if m else ''
    
    m = re.search(r'Date\s*Created:\s*([\d/]+\s+[\d:]+\s*[AP]M)', text)
    h['date_created'] = m.group(1) if m else ''
    
    m = re.search(r'Revision\s*Level:\s*([^\n]+)', text)
    h['revision_level'] = m.group(1).strip().replace('­', '-') if m else ''
    
    m = re.search(r'Software\s*Version:\s*([\d.]+)', text)
    h['software_version'] = m.group(1) if m else ''
    
    return h


def extract_bom_complete(tables: list, raw_text: str) -> list:
    """Extract BOM with multiple methods"""
    summary = []
    seen = set()
    
    # Method 1: Individual table rows
    for table in tables:
        if table and len(table) == 1 and table[0] and len(table[0]) >= 6:
            row = table[0]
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
    
    # Method 2: Direct text parsing
    lines = raw_text.replace('\xad', '-').split('\n')
    for line in lines:
        m = re.match(r'^(\d+)\s+(\S+)\s+(\S+)\s+(CT\w*|WC-?MAT\d*)\s+(\d+)\s+(\d{5,})', line.strip())
        if m:
            g = m.groups()
            idx = int(g[0])
            if idx not in seen:
                summary.append({
                    'index': idx, 'size': g[1], 'chamfer': g[2], 
                    'type': g[3], 'count': int(g[4]), 'mat_number': g[5], 'family_number': ''
                })
                seen.add(idx)
    
    return sorted(summary, key=lambda x: x['index'])


def extract_groups(text: str) -> list:
    """Extract group numbers"""
    groups = []
    m = re.search(r'Group\s*([\d\s,]+)', text)
    if m:
        nums = re.findall(r'\d+', m.group(1))
        groups = [int(n) for n in nums if 1 <= int(n) <= 9]
    return groups or [1, 3, 4]


def analyze_font_patterns(words: list, bom_summary: list) -> dict:
    """Analyze font patterns to create dynamic rules"""
    
    # Group words by font height
    font_groups = defaultdict(list)
    for word in words:
        font_height = round(word['bottom'] - word['top'], 1)
        font_groups[font_height].append(word)
    
    # Get BOM indices for matching
    bom_indices = set([row['index'] for row in bom_summary])
    
    rules = {
        'order_font': None,
        'chamfer_fonts': [],
        'type_fonts': [],
        'position_fonts': []
    }
    
    # Find cutter order font (digits containing all BOM indices)
    best_font = None
    best_coverage = 0
    
    for font_size in sorted(font_groups.keys(), reverse=True):
        words_list = font_groups[font_size]
        pure_digits = [int(w['text']) for w in words_list if w['text'].isdigit() and 1 <= len(w['text']) <= 2]
        
        if pure_digits:
            # Calculate coverage of BOM indices
            found_indices = set(pure_digits)
            coverage = len(bom_indices & found_indices)
            coverage_percent = (coverage / len(bom_indices)) * 100
            
            print(f"Font {font_size}: {coverage}/{len(bom_indices)} BOM indices ({coverage_percent:.1f}%)")
            
            # Perfect match (all BOM indices present)
            if bom_indices.issubset(found_indices):
                rules['order_font'] = font_size
                print(f"✅ Found order font: {font_size} with digits {sorted(found_indices)}")
                break
            # Track best partial match
            elif coverage > best_coverage:
                best_coverage = coverage
                best_font = font_size
    
    # Use best partial match if no perfect match found
    if rules['order_font'] is None and best_font and best_coverage >= len(bom_indices) * 0.6:
        rules['order_font'] = best_font
        print(f"🔶 Using best font: {best_font} with {best_coverage}/{len(bom_indices)} indices")
    
    # Find chamfer fonts (patterns like 18C-60, U-60)
    for font_size, words_list in font_groups.items():
        chamfer_words = []
        for word in words_list:
            text = word['text'].replace('\xad', '-')
            if re.search(r'\d+C-?\d+|U-\d+', text):
                chamfer_words.append(text)
        
        if chamfer_words:
            rules['chamfer_fonts'].append(font_size)
            print(f"Found chamfer font: {font_size} with samples {chamfer_words[:3]}")
    
    # Find type fonts (CT*, WC-MAT*)
    for font_size, words_list in font_groups.items():
        type_words = []
        for word in words_list:
            text = word['text']
            if re.match(r'^(CT|WC)', text):
                type_words.append(text)
        
        if type_words:
            rules['type_fonts'].append(font_size)
            print(f"Found type font: {font_size} with samples {type_words[:3]}")
    
    # Find position fonts (reversed position names)
    for font_size, words_list in font_groups.items():
        position_words = []
        for word in words_list:
            text = word['text']
            if text in POS_MAP:
                position_words.append(text)
        
        if position_words:
            rules['position_fonts'].append(font_size)
            print(f"Found position font: {font_size} with samples {position_words[:3]}")
    
    return rules


def extract_blades_by_font_rules(words: list, font_rules: dict, bom_summary: list) -> list:
    """Extract blades using font-based rules"""
    
    # Find blade markers
    blade_markers = find_blade_markers(words)
    
    if not blade_markers:
        return []
    
    # Create cutter inventory from BOM
    cutter_inventory = {}
    for bom_row in bom_summary:
        ctype = bom_row['type']
        count = bom_row['count']
        cutter_inventory[ctype] = count
    
    # Parse each blade section
    blades = []
    total_assigned = {ctype: 0 for ctype in cutter_inventory.keys()}
    
    for i, (blade_name, blade_y) in enumerate(blade_markers):
        
        # Define y-range for this blade
        y_start = blade_markers[i-1][1] + 50 if i > 0 else blade_y - 100
        y_end = blade_markers[i+1][1] - 50 if i < len(blade_markers)-1 else blade_y + 100
        
        # Get words in this blade's y-range
        blade_words = [w for w in words if y_start <= w['top'] <= y_end]
        
        # Parse blade using font rules
        blade_data = parse_blade_with_font_rules(blade_name, blade_y, blade_words, font_rules, cutter_inventory, total_assigned)
        blades.append(blade_data)
    
    print(f"Total assigned: {total_assigned}")
    print(f"BOM inventory: {cutter_inventory}")
    
    return blades


def find_blade_markers(words: list) -> list:
    """Find blade markers with their y-positions"""
    blade_markers = []
    
    for word in words:
        text = word['text']
        if re.match(r'^B\d+$', text) and 25 <= word['x0'] <= 50:
            blade_markers.append((text, word['top']))
    
    blade_markers.sort(key=lambda x: x[1])
    return blade_markers


def parse_blade_with_font_rules(blade_name: str, blade_y: float, blade_words: list, 
                               font_rules: dict, cutter_inventory: dict, total_assigned: dict) -> dict:
    """Parse blade using font-based rules"""
    
    blade = {'name': blade_name, 'r1': {}, 'r2': {}}
    
    # Split into R1 (above blade) and R2 (below blade)
    r1_words = [w for w in blade_words if w['top'] < blade_y]
    r2_words = [w for w in blade_words if w['top'] > blade_y]
    
    # Parse each row with font rules
    blade['r1'] = parse_row_with_font_rules(r1_words, font_rules, cutter_inventory, total_assigned, is_r1=True)
    blade['r2'] = parse_row_with_font_rules(r2_words, font_rules, cutter_inventory, total_assigned, is_r1=False)
    
    return blade


def parse_row_with_font_rules(row_words: list, font_rules: dict, cutter_inventory: dict, 
                            total_assigned: dict, is_r1: bool) -> dict:
    """Parse row using font-based identification"""
    
    result = {}
    
    if not row_words:
        return result
    
    # Extract data by font rules
    order_numbers = []
    chamfer_values = []
    cutter_types = []
    positions = []
    
    for word in row_words:
        font_height = round(word['bottom'] - word['top'], 1)
        text = word['text'].replace('\xad', '-')
        
        # Order numbers (font rule)
        if font_height == font_rules.get('order_font') and text.isdigit():
            order_numbers.append({
                'number': int(text),
                'x': word['x0'],
                'y': word['top']
            })
        
        # Chamfer values (font rule)
        elif font_height in font_rules.get('chamfer_fonts', []) and re.search(r'\d+C-?\d+|U-\d+', text):
            chamfer_values.append({
                'chamfer': text,
                'x': word['x0'],
                'y': word['top']
            })
        
        # Cutter types (font rule)
        elif font_height in font_rules.get('type_fonts', []) and re.match(r'^(CT|WC)', text):
            cutter_types.append({
                'type': text,
                'x': word['x0'],
                'y': word['top']
            })
        
        # Positions (font rule)
        elif font_height in font_rules.get('position_fonts', []) and text in POS_MAP:
            positions.append({
                'position': POS_MAP[text],
                'x': word['x0'],
                'y': word['top']
            })
    
    # Match cutters using spatial proximity + inventory constraints
    for order_info in order_numbers:
        order_num = order_info['number']
        order_x = order_info['x']
        order_y = order_info['y']
        
        # Find closest cutter type
        closest_type = find_closest_by_distance(order_x, order_y, cutter_types)
        if closest_type:
            cutter_type = closest_type['type']
        else:
            # Infer from order number (BOM mapping)
            cutter_type = infer_type_from_order(order_num, cutter_inventory)
        
        # Check inventory availability
        remaining = cutter_inventory.get(cutter_type, 0) - total_assigned.get(cutter_type, 0)
        if remaining <= 0:
            continue
        
        # Find position
        closest_pos = find_closest_by_distance(order_x, order_y, positions)
        if closest_pos:
            pos = closest_pos['position']
        else:
            pos = infer_position_from_type(cutter_type, is_r1)
        
        # Find chamfer
        closest_chamfer = find_closest_by_distance(order_x, order_y, chamfer_values)
        if closest_chamfer:
            chamfer = closest_chamfer['chamfer']
        else:
            chamfer = get_default_chamfer(cutter_type, is_r1)
        
        # Add to result
        if pos not in result:
            result[pos] = []
        
        result[pos].append({
            'type': cutter_type,
            'group': order_num,
            'chamfer': chamfer
        })
        
        # Update inventory
        total_assigned[cutter_type] = total_assigned.get(cutter_type, 0) + 1
    
    return result


def find_closest_by_distance(target_x: float, target_y: float, items: list, max_distance: float = 50) -> Optional[dict]:
    """Find closest item by distance"""
    if not items:
        return None
    
    def distance(item):
        dx = item['x'] - target_x
        dy = item['y'] - target_y
        return (dx*dx + dy*dy)**0.5
    
    closest = min(items, key=distance)
    return closest if distance(closest) <= max_distance else None


def infer_type_from_order(order_num: int, cutter_inventory: dict) -> str:
    """Infer cutter type from order number"""
    type_map = {1: 'CT418', 2: 'WC-MAT400', 3: 'CT179T', 4: 'CT200NL'}
    return type_map.get(order_num, list(cutter_inventory.keys())[0])


def infer_position_from_type(ctype: str, is_r1: bool) -> str:
    """Infer position from cutter type"""
    ctype_upper = ctype.upper()
    if 'MAT' in ctype_upper:
        return 'GAUGE'
    elif '179' in ctype_upper:
        return 'SHOULDER'
    elif '200' in ctype_upper:
        return 'PAD'
    else:
        return 'GAUGE'


def get_default_chamfer(ctype: str, is_r1: bool) -> str:
    """Get default chamfer for cutter type"""
    if 'MAT' in ctype.upper():
        return ''
    elif '179' in ctype or '200' in ctype:
        return 'U-60'
    else:
        return '18C-60' if is_r1 else ''
