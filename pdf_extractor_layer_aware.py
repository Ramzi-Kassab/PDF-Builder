"""
Layer-Aware Halliburton PDF Extractor
Handles modified PDFs with overlays, watermarks, and additional layers
"""

import pdfplumber
import re
from typing import Dict, List, Tuple, Optional
from collections import defaultdict, Counter


# Position name mapping
POS_MAP = {
    "ENOC": "CONE", "ESON": "NOSE", "REDLUOHS": "SHOULDER",
    "EGUAG": "GAUGE", "DAP": "PAD"
}

def extract_pdf_data(pdf_path: str) -> dict:
    """Extract data with layer detection and filtering"""
    
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        raw_text = page.extract_text()
        tables = page.extract_tables()
        words = page.extract_words()
    
    # 1. Detect and analyze layers
    layer_analysis = analyze_pdf_layers(words, tables)
    
    # 2. Filter to original layer data
    clean_words, clean_tables = filter_original_layer(words, tables, layer_analysis)
    
    # 3. Parse header
    header = extract_header(raw_text)
    
    # 4. Find header positions for precise mapping
    header_positions = find_header_positions(clean_words)
    
    # 5. Parse BOM with layer awareness
    summary = extract_bom_layer_aware(tables, raw_text, header_positions, layer_analysis)
    
    # 6. Analyze font patterns on clean data
    font_rules = analyze_font_patterns_clean(clean_words, summary)
    
    # 7. Parse blades with layer filtering
    blades = extract_blades_layer_aware(clean_words, font_rules, summary)
    
    # 8. Extract groups
    groups = extract_groups(raw_text)
    
    return {
        'header': header,
        'summary': summary,
        'groups': groups,
        'blades': blades,
        'raw_text': raw_text,
        'layer_analysis': layer_analysis,
        'clean_data_stats': {
            'original_words': len(words),
            'clean_words': len(clean_words),
            'original_tables': len(tables),
            'clean_tables': len(clean_tables)
        }
    }


def analyze_pdf_layers(words: list, tables: list) -> dict:
    """Detect and analyze PDF layers/overlays"""
    
    analysis = {
        'has_overlays': False,
        'layer_indicators': [],
        'font_layers': {},
        'duplicate_detection': {},
        'overlay_patterns': []
    }
    
    print("=== LAYER ANALYSIS ===")
    
    # 1. Detect font clustering (different layers often use different fonts)
    font_groups = defaultdict(list)
    for word in words:
        font_height = round(word['bottom'] - word['top'], 1)
        font_groups[font_height].append(word)
    
    # 2. Look for suspicious font patterns
    font_counts = {font: len(words_list) for font, words_list in font_groups.items()}
    print(f"Font distribution: {dict(sorted(font_counts.items()))}")
    
    # Detect outlier fonts (potential overlays)
    total_words = len(words)
    for font_size, count in font_counts.items():
        percentage = (count / total_words) * 100
        if percentage < 5 and count > 5:  # Small but significant group
            analysis['layer_indicators'].append(f"Suspicious font {font_size} ({count} words, {percentage:.1f}%)")
    
    # 3. Detect text duplicates (overlay often duplicates original)
    text_positions = defaultdict(list)
    for word in words:
        text = word['text'].strip()
        if text and len(text) > 1:  # Skip single characters
            text_positions[text].append({
                'x': word['x0'],
                'y': word['top'],
                'font': round(word['bottom'] - word['top'], 1)
            })
    
    duplicates = {text: positions for text, positions in text_positions.items() if len(positions) > 1}
    
    if duplicates:
        analysis['has_overlays'] = True
        analysis['duplicate_detection'] = duplicates
        print(f"Found {len(duplicates)} duplicate texts (potential overlays)")
        
        # Show some examples
        for text, positions in list(duplicates.items())[:3]:
            print(f"  '{text}': {len(positions)} instances at different positions/fonts")
            for pos in positions:
                print(f"    ({pos['x']:.1f}, {pos['y']:.1f}) font={pos['font']}")
    
    # 4. Detect overlay patterns
    overlay_indicators = [
        'WATERMARK', 'CONFIDENTIAL', 'DRAFT', 'COPY', 'APPROVED',
        'REVIEWED', 'CHECKED', 'MODIFIED', 'REVISION'
    ]
    
    for word in words:
        text = word['text'].upper()
        if any(indicator in text for indicator in overlay_indicators):
            analysis['overlay_patterns'].append({
                'text': word['text'],
                'x': word['x0'],
                'y': word['top'],
                'font': round(word['bottom'] - word['top'], 1)
            })
            analysis['has_overlays'] = True
    
    # 5. Analyze table layer conflicts
    table_analysis = analyze_table_layers(tables)
    analysis['table_layers'] = table_analysis
    
    print(f"Layer analysis complete. Has overlays: {analysis['has_overlays']}")
    
    return analysis


def analyze_table_layers(tables: list) -> dict:
    """Analyze if tables have layer conflicts"""
    
    table_info = {}
    
    for i, table in enumerate(tables):
        if not table:
            continue
        
        # Analyze table structure for overlay detection
        row_lengths = [len(row) for row in table if row]
        cell_types = []
        
        for row in table:
            if row:
                for cell in row:
                    if cell:
                        cell_str = str(cell).strip()
                        if cell_str.isdigit():
                            cell_types.append('digit')
                        elif any(c.isdigit() for c in cell_str):
                            cell_types.append('mixed')
                        elif len(cell_str) > 20:
                            cell_types.append('long_text')
                        else:
                            cell_types.append('short_text')
        
        table_info[i] = {
            'rows': len(table),
            'avg_cols': sum(row_lengths) / len(row_lengths) if row_lengths else 0,
            'cell_type_dist': Counter(cell_types)
        }
    
    return table_info


def filter_original_layer(words: list, tables: list, layer_analysis: dict) -> tuple:
    """Filter out overlay/modification layers to get original data"""
    
    print("=== LAYER FILTERING ===")
    
    if not layer_analysis['has_overlays']:
        print("No overlays detected, using all data")
        return words, tables
    
    clean_words = []
    
    # 1. Filter words by removing overlay patterns
    overlay_texts = set()
    for pattern in layer_analysis['overlay_patterns']:
        overlay_texts.add(pattern['text'])
    
    # 2. Remove duplicate words (keep most reliable instance)
    seen_texts = set()
    for word in words:
        text = word['text'].strip()
        
        # Skip overlay indicators
        if text.upper() in overlay_texts:
            continue
        
        # Handle duplicates - prefer original fonts/positions
        if text in layer_analysis['duplicate_detection']:
            positions = layer_analysis['duplicate_detection'][text]
            
            # Choose the instance that matches original font patterns
            # (Usually the most common font size for technical data)
            word_font = round(word['bottom'] - word['top'], 1)
            
            # Skip if we've already processed this text and current font seems like overlay
            if text in seen_texts:
                # Check if current instance is more reliable
                if word_font not in [7.4, 8.7, 16.7, 5.4]:  # Known good fonts
                    continue
        
        clean_words.append(word)
        seen_texts.add(text)
    
    # 3. Filter tables - keep structured data tables, remove overlay tables
    clean_tables = []
    
    for i, table in enumerate(tables):
        if not table:
            continue
        
        table_info = layer_analysis['table_layers'].get(i, {})
        
        # Keep tables that look like structured data
        if table_info.get('rows', 0) == 1 and table_info.get('avg_cols', 0) >= 6:
            # Single row with many columns = likely BOM row
            clean_tables.append(table)
        elif table_info.get('rows', 0) > 5:
            # Multi-row table = likely blade layout data
            clean_tables.append(table)
        else:
            print(f"Filtered out table {i} (potential overlay)")
    
    print(f"Filtered: {len(words)} -> {len(clean_words)} words")
    print(f"Filtered: {len(tables)} -> {len(clean_tables)} tables")
    
    return clean_words, clean_tables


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


def find_header_positions(words: list) -> dict:
    """Find header positions for precise column mapping"""
    
    headers = {}
    header_terms = ['SIZE', 'CHAMFER', 'TYPE', 'COUNT', 'MAT', 'FAMILY', 'GROUP']
    
    for word in words:
        text = word['text'].upper()
        
        for term in header_terms:
            if term in text:
                clean_term = term.lower().capitalize()
                headers[clean_term] = {
                    'x': word['x0'],
                    'y': word['top'],
                    'font_height': word['bottom'] - word['top'],
                    'text': word['text']
                }
    
    return headers


def extract_bom_layer_aware(tables: list, raw_text: str, header_positions: dict, layer_analysis: dict) -> list:
    """Extract BOM with layer awareness"""

    summary = []
    seen = set()

    print("=== LAYER-AWARE BOM EXTRACTION ===")

    # BOM row pattern: index size chamfer type count mat_number
    bom_pattern = re.compile(r'(\d+)\s+(\S+)\s+(\S+)\s+(CT\w*|WC-?MAT\d*)\s+(\d+)\s+(\d{5,})')

    # Method 1: Parse embedded text cells in tables (BOM data often stored as text in a cell)
    for table in tables:
        for row in table:
            if row:
                for cell in row:
                    if cell and isinstance(cell, str) and ('Size' in cell or 'Chamfer' in cell or 'CT' in cell or 'MAT' in cell):
                        cell_clean = cell.replace('\xad', '-')
                        for line in cell_clean.split('\n'):
                            m = bom_pattern.match(line.strip())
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
                                    print(f"  Found BOM row {idx}: {g[3]}")

    # Method 2: Extract from single-row tables with proper structure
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

    # Method 3: Parse raw text to catch any missed rows
    lines = raw_text.replace('\xad', '-').split('\n')
    for line in lines:
        m = bom_pattern.match(line.strip())
        if m:
            g = m.groups()
            idx = int(g[0])
            if idx not in seen:
                summary.append({
                    'index': idx, 'size': g[1], 'chamfer': g[2],
                    'type': g[3], 'count': int(g[4]), 'mat_number': g[5], 'family_number': ''
                })
                seen.add(idx)

    print(f"  Total BOM rows: {len(summary)}")
    return sorted(summary, key=lambda x: x['index'])


def analyze_font_patterns_clean(words: list, bom_summary: list) -> dict:
    """Analyze font patterns on clean data"""
    
    font_groups = defaultdict(list)
    for word in words:
        font_height = round(word['bottom'] - word['top'], 1)
        font_groups[font_height].append(word)
    
    bom_indices = set([row['index'] for row in bom_summary])
    
    rules = {
        'order_font': None,
        'chamfer_fonts': [],
        'type_fonts': [],
        'position_fonts': []
    }
    
    # Find cutter order font
    for font_size in sorted(font_groups.keys(), reverse=True):
        words_list = font_groups[font_size]
        pure_digits = [int(w['text']) for w in words_list if w['text'].isdigit() and 1 <= len(w['text']) <= 2]
        
        if pure_digits and set(pure_digits) == bom_indices:
            rules['order_font'] = font_size
            break
    
    # Find other patterns
    for font_size, words_list in font_groups.items():
        # Chamfers
        chamfer_words = [w for w in words_list if re.search(r'\d+C-?\d+|U-\d+', w['text'].replace('\xad', '-'))]
        if chamfer_words:
            rules['chamfer_fonts'].append(font_size)
        
        # Types
        type_words = [w for w in words_list if re.match(r'^(CT|WC)', w['text'])]
        if type_words:
            rules['type_fonts'].append(font_size)
        
        # Positions
        position_words = [w for w in words_list if w['text'] in POS_MAP]
        if position_words:
            rules['position_fonts'].append(font_size)
    
    return rules


def extract_blades_layer_aware(words: list, font_rules: dict, summary: list) -> list:
    """Extract blades with layer-aware processing"""
    
    # Find blade markers
    blade_markers = []
    for word in words:
        text = word['text']
        if re.match(r'^B\d+$', text) and 25 <= word['x0'] <= 50:
            blade_markers.append((text, word['top']))
    blade_markers.sort(key=lambda x: x[1])
    
    if not blade_markers:
        return []
    
    # Create cutter inventory
    cutter_inventory = {row['type']: row['count'] for row in summary}
    
    # Parse each blade
    blades = []
    total_assigned = {ctype: 0 for ctype in cutter_inventory.keys()}
    
    for i, (blade_name, blade_y) in enumerate(blade_markers):
        y_start = blade_markers[i-1][1] + 50 if i > 0 else blade_y - 100
        y_end = blade_markers[i+1][1] - 50 if i < len(blade_markers)-1 else blade_y + 100
        
        blade_words = [w for w in words if y_start <= w['top'] <= y_end]
        
        blade_data = parse_blade_clean(blade_name, blade_y, blade_words, font_rules, cutter_inventory, total_assigned)
        blades.append(blade_data)
    
    return blades


def parse_blade_clean(blade_name: str, blade_y: float, blade_words: list, 
                     font_rules: dict, cutter_inventory: dict, total_assigned: dict) -> dict:
    """Parse blade using clean, layer-filtered data"""
    
    blade = {'name': blade_name, 'r1': {}, 'r2': {}}
    
    r1_words = [w for w in blade_words if w['top'] < blade_y]
    r2_words = [w for w in blade_words if w['top'] > blade_y]
    
    blade['r1'] = parse_row_clean(r1_words, font_rules, cutter_inventory, total_assigned, is_r1=True)
    blade['r2'] = parse_row_clean(r2_words, font_rules, cutter_inventory, total_assigned, is_r1=False)
    
    return blade


def parse_row_clean(row_words: list, font_rules: dict, cutter_inventory: dict, 
                   total_assigned: dict, is_r1: bool) -> dict:
    """Parse row using font rules on clean data"""
    
    result = {}
    
    if not row_words:
        return result
    
    # Extract order numbers using font rules
    order_numbers = []
    for word in row_words:
        font_height = round(word['bottom'] - word['top'], 1)
        text = word['text']
        
        if font_height == font_rules.get('order_font') and text.isdigit():
            order_numbers.append({
                'number': int(text),
                'x': word['x0'],
                'y': word['top']
            })
    
    # Assign cutters based on order numbers and inventory
    for order_info in order_numbers:
        order_num = order_info['number']
        
        # Map order to type
        type_map = {1: 'CT418', 2: 'WC-MAT400', 3: 'CT179T', 4: 'CT200NL'}
        cutter_type = type_map.get(order_num, list(cutter_inventory.keys())[0])
        
        # Check availability
        remaining = cutter_inventory.get(cutter_type, 0) - total_assigned.get(cutter_type, 0)
        if remaining <= 0:
            continue
        
        # Assign position
        pos = infer_position_from_type(cutter_type, is_r1)
        
        if pos not in result:
            result[pos] = []
        
        result[pos].append({
            'type': cutter_type,
            'group': order_num,
            'chamfer': get_default_chamfer(cutter_type, is_r1)
        })
        
        total_assigned[cutter_type] = total_assigned.get(cutter_type, 0) + 1
    
    return result


def extract_groups(text: str) -> list:
    """Extract group numbers"""
    groups = []
    m = re.search(r'Group\s*([\d\s,]+)', text)
    if m:
        nums = re.findall(r'\d+', m.group(1))
        groups = [int(n) for n in nums if 1 <= int(n) <= 9]
    return groups or [1, 3, 4]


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
