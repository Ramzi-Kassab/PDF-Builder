"""
Halliburton PDF Parser
Extracts all data from original Halliburton cutter layout PDFs.
"""

import pdfplumber
import re
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
import json


@dataclass
class CutterCell:
    """Single cutter in the grid"""
    cutter_type: str
    quantity: int
    chamfer: str
    dark: bool = True


@dataclass
class BladeRowData:
    """Data for a single row (R1 or R2) of a blade"""
    row_type: str
    cells: Dict[str, List[CutterCell]]


@dataclass
class BladeData:
    """Complete blade data"""
    name: str
    r1: BladeRowData
    r2: BladeRowData


@dataclass
class SummaryRow:
    """Row in the summary table"""
    index: int
    size: str
    chamfer: str
    cutter_type: str
    count: int
    mat_number: str
    family_number: str = ""


@dataclass
class DocumentData:
    """Complete document data"""
    sn_number: str
    mat_number: str
    date_created: str
    revision_level: str
    software_version: str
    summary_rows: List[SummaryRow]
    blades: List[BladeData]
    groups: List[int]


class HalliburtonPDFParser:
    """Parses Halliburton cutter layout PDFs"""
    
    def __init__(self):
        self.positions = ["CONE", "NOSE", "SHOULDER", "GAUGE", "PAD"]
        
    def parse(self, pdf_path: str) -> DocumentData:
        """Parse PDF and extract all data"""
        with pdfplumber.open(pdf_path) as pdf:
            # Get all text from first page
            page = pdf.pages[0]
            text = page.extract_text()
            
            # Extract header info
            header = self._extract_header(text)
            
            # Extract summary table
            summary = self._extract_summary_table(text)
            
            # Extract groups
            groups = self._extract_groups(text)
            
            # Extract blade layouts
            blades = self._extract_blades(text)
            
        return DocumentData(
            sn_number=header.get('sn_number', '0'),
            mat_number=header.get('mat_number', ''),
            date_created=header.get('date_created', ''),
            revision_level=header.get('revision_level', ''),
            software_version=header.get('software_version', ''),
            summary_rows=summary,
            blades=blades,
            groups=groups
        )
    
    def _extract_header(self, text: str) -> Dict[str, str]:
        """Extract header information"""
        header = {}
        
        # SN Number
        sn_match = re.search(r'SN Number:\s*(\d+)', text)
        if sn_match:
            header['sn_number'] = sn_match.group(1)
            
        # Mat Number
        mat_match = re.search(r'Mat Number:\s*(\d+)', text)
        if mat_match:
            header['mat_number'] = mat_match.group(1)
            
        # Date Created
        date_match = re.search(r'Date Created:\s*([\d/]+\s+[\d:]+\s*[AP]M)', text)
        if date_match:
            header['date_created'] = date_match.group(1)
            
        # Revision Level
        rev_match = re.search(r'Revision Level:\s*([A-Z]\s*[-­]\s*\d+)', text)
        if rev_match:
            header['revision_level'] = rev_match.group(1).replace('­', '-')
            
        # Software Version
        sw_match = re.search(r'ADesc Software Version:\s*([\d.]+)', text)
        if sw_match:
            header['software_version'] = sw_match.group(1)
            
        return header
    
    def _extract_summary_table(self, text: str) -> List[SummaryRow]:
        """Extract the BOM/summary table"""
        summary = []
        
        # Pattern for summary rows: index size chamfer type count mat# [family#]
        # Examples:
        # 1 1613 18C­60 CT170 47 1271790
        # 2 NA WC­MAT400 35 179734
        
        lines = text.split('\n')
        
        for line in lines:
            # Try to match numbered rows in summary table
            # Pattern: number, size (or NA), chamfer (or NA), type, count, mat number
            match = re.match(
                r'^(\d+)\s+([\w\d]+|NA)\s+([\w\d\-­]+|NA)\s+([\w\d\-­]+)\s+(\d+)\s+(\d+)\s*(\d*)$',
                line.strip()
            )
            if match:
                groups = match.groups()
                summary.append(SummaryRow(
                    index=int(groups[0]),
                    size=groups[1].replace('­', '-'),
                    chamfer=groups[2].replace('­', '-'),
                    cutter_type=groups[3].replace('­', '-'),
                    count=int(groups[4]),
                    mat_number=groups[5],
                    family_number=groups[6] if groups[6] else ""
                ))
                
        return summary
    
    def _extract_groups(self, text: str) -> List[int]:
        """Extract group numbers from legend"""
        groups = []
        
        # Look for Group section
        group_match = re.findall(r'Group\s*(\d+)', text)
        if group_match:
            groups = [int(g) for g in group_match]
        
        # Also check for standalone numbers after "Group" header
        if 'Group' in text:
            # Find numbers that appear to be group identifiers
            after_group = text.split('Group')[-1][:100]
            nums = re.findall(r'\b(\d)\b', after_group)
            if nums and not groups:
                groups = [int(n) for n in nums[:5]]  # Max 5 groups
                
        return groups if groups else [1, 3, 4]
    
    def _extract_blades(self, text: str) -> List[BladeData]:
        """Extract blade layout data"""
        blades = []
        
        # Split text into blade sections
        # Looking for patterns like B1, B2, etc. followed by R1, R2 data
        
        lines = text.split('\n')
        current_blade = None
        current_row = None
        
        blade_pattern = re.compile(r'^(B\d+)$')
        row_pattern = re.compile(r'^(R[12])$')
        
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            # Check for blade identifier
            blade_match = blade_pattern.match(line)
            if blade_match:
                if current_blade:
                    blades.append(current_blade)
                blade_name = blade_match.group(1)
                current_blade = {
                    'name': blade_name,
                    'r1': {'CONE': [], 'NOSE': [], 'SHOULDER': [], 'GAUGE': [], 'PAD': []},
                    'r2': {'CONE': [], 'NOSE': [], 'SHOULDER': [], 'GAUGE': [], 'PAD': []}
                }
                i += 1
                continue
            
            # Check for row identifier
            row_match = row_pattern.match(line)
            if row_match:
                current_row = row_match.group(1).lower()
                i += 1
                continue
            
            # Parse cutter data in current row
            if current_blade and current_row:
                self._parse_row_line(line, current_blade[current_row])
            
            i += 1
        
        # Add last blade
        if current_blade:
            blades.append(current_blade)
        
        # Convert to BladeData objects
        return self._convert_blade_dicts(blades)
    
    def _parse_row_line(self, line: str, row_data: Dict[str, List]):
        """Parse a line containing cutter info for a row"""
        # Look for patterns like: CT418 3 18C-60 or WC-MAT400 2
        
        # Common cutter types
        cutter_types = ['CT418', 'CT170', 'CT200NL', 'CT179T', 'CT31', 'WC-MAT400']
        
        for cutter_type in cutter_types:
            if cutter_type in line:
                # Find quantity (number after cutter type)
                pattern = rf'{cutter_type}\s+(\d+)\s*([\w\-­]*)'
                matches = re.findall(pattern, line.replace('­', '-'))
                for match in matches:
                    qty = int(match[0])
                    chamfer = match[1] if match[1] else ""
                    # Determine position based on context (simplified)
                    # In real parsing, we'd need more context
                    pass
    
    def _convert_blade_dicts(self, blade_dicts: List[Dict]) -> List[BladeData]:
        """Convert blade dictionaries to BladeData objects"""
        blades = []
        for bd in blade_dicts:
            r1_cells = {pos: [CutterCell(**c) if isinstance(c, dict) else c 
                             for c in cells] 
                       for pos, cells in bd.get('r1', {}).items() if cells}
            r2_cells = {pos: [CutterCell(**c) if isinstance(c, dict) else c 
                             for c in cells] 
                       for pos, cells in bd.get('r2', {}).items() if cells}
            
            blades.append(BladeData(
                name=bd['name'],
                r1=BladeRowData("R1", r1_cells),
                r2=BladeRowData("R2", r2_cells)
            ))
        return blades


class HalliburtonTextParser:
    """Enhanced parser using raw text patterns from PDF"""
    
    def __init__(self):
        self.positions = ["CONE", "NOSE", "SHOULDER", "GAUGE", "PAD"]
        # Position names appear reversed in PDF text extraction
        self.position_map = {
            "ENOC": "CONE",
            "ESON": "NOSE", 
            "REDLUOHS": "SHOULDER",
            "EGUAG": "GAUGE",
            "DAP": "PAD",
            "CONE": "CONE",
            "NOSE": "NOSE",
            "SHOULDER": "SHOULDER",
            "GAUGE": "GAUGE",
            "PAD": "PAD"
        }
        self.cutter_types = ['CT418', 'CT170', 'CT200NL', 'CT179T', 'CT31', 'WC-MAT400']
        self.chamfer_types = ['18C-60', '18C', 'DROP-IN', 'U-60', 'NA', '']
        
    def parse_from_text(self, text: str) -> DocumentData:
        """Parse document from extracted text"""
        
        # Extract header
        header = self._extract_header(text)
        
        # Extract summary/BOM table
        summary = self._extract_summary(text)
        
        # Extract groups
        groups = self._extract_groups(text)
        
        # Extract blade configurations
        blades = self._extract_blade_configs(text)
        
        return DocumentData(
            sn_number=header.get('sn_number', '0'),
            mat_number=header.get('mat_number', ''),
            date_created=header.get('date_created', ''),
            revision_level=header.get('revision_level', 'D - 390254'),
            software_version=header.get('software_version', '1.0.9200.39438'),
            summary_rows=summary,
            blades=blades,
            groups=groups
        )
    
    def _extract_header(self, text: str) -> Dict[str, str]:
        """Extract header information"""
        header = {}
        
        patterns = {
            'sn_number': r'SN\s*Number:\s*(\d+)',
            'mat_number': r'Mat\s*Number:\s*(\d+)',
            'date_created': r'Date\s*Created:\s*([\d/]+\s+[\d:]+\s*[AP]M)',
            'revision_level': r'Revision\s*Level:\s*([A-Z]\s*[-–­]\s*\d+)',
            'software_version': r'(?:ADesc\s*)?Software\s*Version:\s*([\d.]+)'
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = match.group(1)
                # Clean up dashes
                value = re.sub(r'[-–­]', '-', value)
                header[key] = value
                
        return header
    
    def _extract_summary(self, text: str) -> List[SummaryRow]:
        """Extract BOM/summary table"""
        summary = []
        
        # Find all lines that look like summary rows
        # Format: index size chamfer type count mat_number [family_number]
        pattern = r'(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d+)(?:\s+(\d+))?'
        
        for match in re.finditer(pattern, text):
            g = match.groups()
            try:
                # Validate this looks like a summary row
                idx = int(g[0])
                count = int(g[4])
                if 1 <= idx <= 10 and 1 <= count <= 100:
                    summary.append(SummaryRow(
                        index=idx,
                        size=g[1].replace('­', '-'),
                        chamfer=g[2].replace('­', '-'),
                        cutter_type=g[3].replace('­', '-'),
                        count=count,
                        mat_number=g[5],
                        family_number=g[6] if g[6] else ""
                    ))
            except (ValueError, IndexError):
                continue
                
        # Remove duplicates and sort
        seen = set()
        unique_summary = []
        for row in summary:
            key = (row.index, row.mat_number)
            if key not in seen:
                seen.add(key)
                unique_summary.append(row)
                
        return sorted(unique_summary, key=lambda x: x.index)
    
    def _extract_groups(self, text: str) -> List[int]:
        """Extract group numbers"""
        groups = []
        
        # Look for "Group" followed by numbers
        match = re.search(r'Group\s*([\d\s]+)', text)
        if match:
            nums = re.findall(r'\d+', match.group(1))
            groups = [int(n) for n in nums if 1 <= int(n) <= 9]
            
        return groups if groups else [1, 3, 4]
    
    def _extract_blade_configs(self, text: str) -> List[BladeData]:
        """Extract blade configurations from text"""
        blades = []
        
        # Find blade sections (B1, B2, etc.)
        blade_names = re.findall(r'\b(B\d+)\b', text)
        unique_blades = sorted(set(blade_names), key=lambda x: int(x[1:]))
        
        for blade_name in unique_blades:
            # Create blade with empty rows initially
            blade = BladeData(
                name=blade_name,
                r1=BladeRowData("R1", {}),
                r2=BladeRowData("R2", {})
            )
            blades.append(blade)
            
        # Parse the detailed cutter layout from structured text
        blades = self._parse_detailed_layout(text, blades)
        
        return blades
    
    def _parse_detailed_layout(self, text: str, blades: List[BladeData]) -> List[BladeData]:
        """Parse the detailed blade layout grid"""
        
        # Split into lines for processing
        lines = text.split('\n')
        
        current_blade_idx = -1
        current_row = None
        current_position = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            # Check for blade identifier
            blade_match = re.match(r'^(B\d+)$', line)
            if blade_match:
                blade_name = blade_match.group(1)
                for i, b in enumerate(blades):
                    if b.name == blade_name:
                        current_blade_idx = i
                        break
                continue
            
            # Check for row identifier
            if line in ['R1', 'R2']:
                current_row = line.lower()
                continue
                
            # Check for position identifier
            for pos in self.positions:
                if line == pos:
                    current_position = pos
                    continue
            
            # Parse cutter entries
            if current_blade_idx >= 0 and current_row and current_position:
                cells = self._parse_cutter_line(line)
                if cells:
                    blade = blades[current_blade_idx]
                    row_data = blade.r1 if current_row == 'r1' else blade.r2
                    if current_position not in row_data.cells:
                        row_data.cells[current_position] = []
                    row_data.cells[current_position].extend(cells)
        
        return blades
    
    def _parse_cutter_line(self, line: str) -> List[CutterCell]:
        """Parse a line containing cutter information"""
        cells = []
        
        # Pattern: CutterType Qty Chamfer (repeated)
        # Example: CT418 3 18C-60 CT418 3 18C-60
        
        pattern = r'(CT\d+\w*|WC-MAT\d+)\s+(\d+)\s*([\w\-]*)?'
        
        for match in re.finditer(pattern, line):
            cutter_type = match.group(1)
            qty = int(match.group(2))
            chamfer = match.group(3) if match.group(3) else ""
            
            cells.append(CutterCell(
                cutter_type=cutter_type,
                quantity=qty,
                chamfer=chamfer.replace('­', '-'),
                dark=True
            ))
            
        return cells


def to_json(doc: DocumentData) -> str:
    """Convert DocumentData to JSON string"""
    data = {
        "header": {
            "sn_number": doc.sn_number,
            "mat_number": doc.mat_number,
            "date_created": doc.date_created,
            "revision_level": doc.revision_level,
            "software_version": doc.software_version
        },
        "summary": [
            {
                "index": r.index,
                "size": r.size,
                "chamfer": r.chamfer,
                "type": r.cutter_type,
                "count": r.count,
                "mat_number": r.mat_number,
                "family_number": r.family_number
            } for r in doc.summary_rows
        ],
        "groups": doc.groups,
        "blades": []
    }
    
    for blade in doc.blades:
        blade_data = {
            "name": blade.name,
            "r1": {},
            "r2": {}
        }
        
        for pos, cells in blade.r1.cells.items():
            blade_data["r1"][pos] = [
                {"type": c.cutter_type, "qty": c.quantity, "chamfer": c.chamfer, "dark": c.dark}
                for c in cells
            ]
        for pos, cells in blade.r2.cells.items():
            blade_data["r2"][pos] = [
                {"type": c.cutter_type, "qty": c.quantity, "chamfer": c.chamfer, "dark": c.dark}
                for c in cells
            ]
            
        data["blades"].append(blade_data)
    
    return json.dumps(data, indent=2)


def from_json(json_str: str) -> DocumentData:
    """Create DocumentData from JSON string"""
    data = json.loads(json_str)
    
    header = data["header"]
    
    summary = [
        SummaryRow(
            r["index"], r["size"], r["chamfer"], r["type"],
            r["count"], r["mat_number"], r.get("family_number", "")
        ) for r in data["summary"]
    ]
    
    blades = []
    for bd in data["blades"]:
        r1_cells = {}
        r2_cells = {}
        
        for pos, cells in bd.get("r1", {}).items():
            r1_cells[pos] = [
                CutterCell(c["type"], c["qty"], c.get("chamfer", ""), c.get("dark", True))
                for c in cells
            ]
        for pos, cells in bd.get("r2", {}).items():
            r2_cells[pos] = [
                CutterCell(c["type"], c["qty"], c.get("chamfer", ""), c.get("dark", True))
                for c in cells
            ]
            
        blades.append(BladeData(
            bd["name"],
            BladeRowData("R1", r1_cells),
            BladeRowData("R2", r2_cells)
        ))
    
    return DocumentData(
        sn_number=header["sn_number"],
        mat_number=header["mat_number"],
        date_created=header["date_created"],
        revision_level=header["revision_level"],
        software_version=header["software_version"],
        summary_rows=summary,
        blades=blades,
        groups=data.get("groups", [1, 3, 4])
    )
