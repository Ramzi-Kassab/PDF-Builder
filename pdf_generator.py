"""
Halliburton PDF Generator - Improved Version
Generates PDFs matching the original Halliburton cutter specification format.
"""

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch, mm
from reportlab.lib.colors import HexColor, white, black, gray, lightgrey, Color
from reportlab.pdfgen import canvas
from pdf_parser import DocumentData, SummaryRow, BladeData, BladeRowData, CutterCell
from typing import List, Dict


class Colors:
    """Color palette matching Halliburton document style"""
    HALLIBURTON_RED = HexColor("#C8102E")
    TABLE_HEADER_BG = HexColor("#666666")
    TABLE_BORDER = black
    
    # Cutter circle - matching original gray
    CUTTER_GRAY = HexColor("#808080")
    
    # Grid colors - white background like original
    GRID_BG = white
    GRID_BORDER = black
    
    # Group legend colors
    GROUP_1 = white  # Outline only
    GROUP_3 = HexColor("#808080")  # Gray filled
    GROUP_4 = HexColor("#B0B0B0")  # Light gray


class HalliburtonPDFGenerator:
    """Generates Halliburton-style PDFs matching original format"""
    
    def __init__(self, pagesize=letter):
        self.pagesize = pagesize
        self.width, self.height = pagesize
        self.margin_left = 20
        self.margin_right = 20
        self.margin_top = 20
        
        # Cell dimensions - adjusted to match original
        self.cell_width = 38
        self.cell_height = 42
        self.circle_radius = 12
        
        # Blade layout
        self.blade_label_width = 30
        self.row_label_width = 18
        self.position_label_width = 8
        
    def generate(self, doc: DocumentData, output_path: str) -> str:
        """Generate the PDF"""
        c = canvas.Canvas(output_path, pagesize=self.pagesize)
        
        y_cursor = self.height - self.margin_top
        
        # Draw header
        y_cursor = self._draw_header(c, doc, y_cursor)
        
        # Draw summary table and group legend side by side
        y_cursor = self._draw_summary_and_legend(c, doc, y_cursor)
        
        # Draw blade layouts
        y_cursor -= 20
        y_cursor = self._draw_all_blades(c, doc.blades, y_cursor)
        
        c.save()
        return output_path
        
    def _draw_header(self, c: canvas.Canvas, doc: DocumentData, y: float) -> float:
        """Draw header section matching original"""
        x = self.margin_left
        
        # HALLIBURTON red banner
        banner_width = 160
        banner_height = 24
        c.setFillColor(Colors.HALLIBURTON_RED)
        c.rect(x, y - banner_height, banner_width, banner_height, fill=1, stroke=0)
        
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(x + 12, y - 17, "HALLIBURTON")
        
        # Header info boxes - matching original layout
        info_x = x + banner_width + 15
        box_height = 18
        
        # Row 1: SN Number, Mat Number, Date Created
        info_items = [
            ("SN Number:", doc.sn_number, 85),
            ("Mat Number:", doc.mat_number, 100),
            ("Date Created:", doc.date_created, 160),
        ]
        
        x_pos = info_x
        for label, value, width in info_items:
            # Box border
            c.setStrokeColor(Colors.TABLE_BORDER)
            c.setLineWidth(0.5)
            c.rect(x_pos, y - box_height, width, box_height, fill=0, stroke=1)
            
            # Text
            c.setFillColor(black)
            c.setFont("Helvetica", 7)
            c.drawString(x_pos + 4, y - 12, f"{label} {value}")
            
            x_pos += width
            
        # Row 2: Revision Level, Software Version
        y_row2 = y - box_height - 2
        info_items2 = [
            ("Revision Level:", doc.revision_level, 170),
            ("ADesc Software Version:", doc.software_version, 175),
        ]
        
        x_pos = info_x
        for label, value, width in info_items2:
            c.setStrokeColor(Colors.TABLE_BORDER)
            c.rect(x_pos, y_row2 - box_height, width, box_height, fill=0, stroke=1)
            c.setFillColor(black)
            c.setFont("Helvetica", 7)
            c.drawString(x_pos + 4, y_row2 - 12, f"{label} {value}")
            x_pos += width
            
        return y_row2 - box_height - 10
        
    def _draw_summary_and_legend(self, c: canvas.Canvas, doc: DocumentData, y: float) -> float:
        """Draw summary table and group legend side by side"""
        x = self.margin_left + 30
        
        # Column widths matching original
        col_widths = [25, 55, 65, 80, 50, 60, 60]
        headers = ["", "Size", "Chamfer", "Type", "Count", "Mat #", "Family #"]
        row_height = 14
        
        total_width = sum(col_widths)
        
        # Header row
        c.setFillColor(Colors.TABLE_HEADER_BG)
        c.rect(x, y - row_height, total_width, row_height, fill=1, stroke=1)
        
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 8)
        x_pos = x
        for header, width in zip(headers, col_widths):
            c.drawCentredString(x_pos + width/2, y - 10, header)
            x_pos += width
            
        # Data rows
        for i, row in enumerate(doc.summary_rows):
            row_y = y - (i + 2) * row_height
            
            # Alternating colors
            if i % 2 == 0:
                c.setFillColor(HexColor("#F5F5F5"))
            else:
                c.setFillColor(white)
            c.rect(x, row_y, total_width, row_height, fill=1, stroke=1)
            
            row_data = [
                str(row.index),
                row.size,
                row.chamfer,
                row.cutter_type,
                str(row.count),
                row.mat_number,
                row.family_number
            ]
            
            c.setFillColor(black)
            c.setFont("Helvetica", 8)
            x_pos = x
            for value, width in zip(row_data, col_widths):
                c.drawCentredString(x_pos + width/2, row_y + 4, value)
                x_pos += width
        
        # Group legend - to the right of table
        self._draw_group_legend(c, doc.groups, x + total_width + 30, y)
        
        return y - (len(doc.summary_rows) + 2) * row_height
        
    def _draw_group_legend(self, c: canvas.Canvas, groups: List[int], x: float, y: float):
        """Draw group legend matching original"""
        # "Group" header
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(black)
        c.drawCentredString(x + 25, y - 8, "Group")
        
        for i, group in enumerate(groups):
            box_y = y - 25 - i * 22
            box_size = 16
            
            # Draw box with appropriate fill
            c.setStrokeColor(black)
            c.setLineWidth(1)
            
            if group == 1:
                c.setFillColor(white)
            elif group == 3:
                c.setFillColor(Colors.GROUP_3)
            elif group == 4:
                c.setFillColor(Colors.GROUP_4)
            else:
                c.setFillColor(Colors.CUTTER_GRAY)
                
            c.rect(x, box_y, box_size, box_size, fill=1, stroke=1)
            
            # Group number
            c.setFillColor(black)
            c.setFont("Helvetica", 9)
            c.drawString(x + box_size + 8, box_y + 4, str(group))
            
    def _draw_all_blades(self, c: canvas.Canvas, blades: List[BladeData], y_start: float) -> float:
        """Draw all blade layouts"""
        y_cursor = y_start
        
        for blade in blades:
            blade_height = self._draw_blade(c, blade, y_cursor)
            y_cursor -= blade_height + 12
            
            # New page if needed
            if y_cursor < 100:
                c.showPage()
                y_cursor = self.height - self.margin_top - 20
                
        return y_cursor
        
    def _draw_blade(self, c: canvas.Canvas, blade: BladeData, y_top: float) -> float:
        """Draw a single blade matching original layout"""
        x = self.margin_left
        
        # Calculate blade dimensions
        r1_width = self._calculate_row_width(blade.r1)
        r2_width = self._calculate_row_width(blade.r2)
        max_row_width = max(r1_width, r2_width, 200)
        
        blade_height = 2 * self.cell_height + 4
        total_width = self.blade_label_width + max_row_width
        
        # Outer border for entire blade block
        c.setStrokeColor(black)
        c.setLineWidth(1.5)
        c.rect(x, y_top - blade_height, total_width, blade_height, fill=0, stroke=1)
        
        # Blade name box (left column)
        c.setFillColor(white)
        c.setLineWidth(1)
        c.rect(x, y_top - blade_height, self.blade_label_width, blade_height, fill=1, stroke=1)
        
        # Blade name
        c.setFillColor(black)
        c.setFont("Helvetica-Bold", 16)
        c.drawCentredString(x + self.blade_label_width/2, y_top - blade_height/2 - 5, blade.name)
        
        # Draw R1 row
        r1_y = y_top - self.cell_height
        self._draw_blade_row(c, blade.r1, x + self.blade_label_width, r1_y, max_row_width)
        
        # Horizontal line between R1 and R2
        c.setLineWidth(0.5)
        c.line(x + self.blade_label_width, r1_y, x + total_width, r1_y)
        
        # Draw R2 row
        r2_y = r1_y - self.cell_height - 2
        self._draw_blade_row(c, blade.r2, x + self.blade_label_width, r2_y, max_row_width)
        
        return blade_height
        
    def _draw_blade_row(self, c: canvas.Canvas, row: BladeRowData, x_start: float, y: float, max_width: float):
        """Draw a blade row matching original layout"""
        x_current = x_start
        
        # Row label (R1/R2) - vertical text
        c.setFillColor(white)
        c.setStrokeColor(black)
        c.setLineWidth(0.5)
        c.rect(x_current, y, self.row_label_width, self.cell_height, fill=1, stroke=1)
        
        # Draw R1/R2 text vertically
        c.setFillColor(black)
        c.setFont("Helvetica-Bold", 8)
        c.saveState()
        c.translate(x_current + self.row_label_width/2 + 3, y + self.cell_height/2)
        c.rotate(90)
        c.drawCentredString(0, 0, row.row_type)
        c.restoreState()
        
        x_current += self.row_label_width
        
        # Draw each position's cells
        positions = ["CONE", "NOSE", "SHOULDER", "GAUGE", "PAD"]
        
        for pos in positions:
            cells = row.cells.get(pos, [])
            if cells:
                x_current = self._draw_position_cells(c, pos, cells, x_current, y)
                
    def _draw_position_cells(self, c: canvas.Canvas, position: str, cells: List[CutterCell], 
                             x: float, y: float) -> float:
        """Draw cells for a position matching original"""
        num_cells = len(cells)
        total_width = num_cells * self.cell_width
        
        # White background for cells (matching original)
        c.setFillColor(white)
        c.setStrokeColor(black)
        c.setLineWidth(0.5)
        c.rect(x, y, total_width, self.cell_height, fill=1, stroke=1)
        
        # Position label - vertical, at left edge
        c.setFillColor(black)
        c.setFont("Helvetica-Bold", 6)
        c.saveState()
        c.translate(x + 6, y + self.cell_height/2)
        c.rotate(90)
        c.drawCentredString(0, 0, position)
        c.restoreState()
        
        # Draw each cutter cell
        for i, cell in enumerate(cells):
            cell_x = x + i * self.cell_width + self.cell_width/2
            self._draw_cutter_cell(c, cell, cell_x, y)
            
            # Vertical separator between cells (light line)
            if i > 0:
                c.setStrokeColor(HexColor("#CCCCCC"))
                c.setLineWidth(0.3)
                c.line(x + i * self.cell_width, y + 2, x + i * self.cell_width, y + self.cell_height - 2)
        
        return x + total_width
                
    def _draw_cutter_cell(self, c: canvas.Canvas, cell: CutterCell, center_x: float, y: float):
        """Draw individual cutter cell matching original layout"""
        
        # Cutter type text (top) - matching original font size
        c.setFillColor(black)
        c.setFont("Helvetica", 7)
        c.drawCentredString(center_x, y + self.cell_height - 8, cell.cutter_type)
        
        # Circle with quantity - centered
        circle_y = y + self.cell_height/2 + 2
        
        # Circle fill - gray for most cutters
        c.setFillColor(Colors.CUTTER_GRAY)
        c.setStrokeColor(black)
        c.setLineWidth(1)
        c.circle(center_x, circle_y, self.circle_radius, fill=1, stroke=1)
        
        # Quantity number in circle - white text
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 11)
        c.drawCentredString(center_x, circle_y - 4, str(cell.quantity))
        
        # Chamfer text (bottom) - matching original font size
        if cell.chamfer:
            c.setFillColor(black)
            c.setFont("Helvetica", 6)
            c.drawCentredString(center_x, y + 4, cell.chamfer)
            
    def _calculate_row_width(self, row: BladeRowData) -> float:
        """Calculate total width needed for a row"""
        total_cells = sum(len(cells) for cells in row.cells.values())
        return self.row_label_width + total_cells * self.cell_width
