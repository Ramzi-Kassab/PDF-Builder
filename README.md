# Halliburton PDF Generator

**Dynamic PDF Extraction** - Works with ANY Halliburton BOM/CL PDF

## Quick Start
```bash
pip install -r requirements.txt
python app.py
```
Open http://localhost:5000

## Features

### Dynamic BOM Extraction
- Parses any number of BOM rows (not hardcoded)
- Extracts: Size, Chamfer, Type, Count, Mat#, Family#
- Multiple extraction methods for reliability

### Dynamic Blade Layout Extraction
- Parses any number of blades (B1, B2, B3...)
- Parses any number of rows (R1, R2...)
- Extracts cutter types, groups, and chamfers
- Type-based position inference

### Header Extraction
- SN Number
- Mat Number
- Date Created
- Revision Level
- Software Version

## How It Works

The extractor (`pdf_extractor.py`) uses:
1. **Table extraction** via pdfplumber
2. **Regex parsing** as fallback
3. **Type inference** for cutter positions

No hardcoded values - works with different:
- Number of BOM rows
- Number of blades
- Number of cutters per blade
- Cutter types and groups

## Files
- `app.py` - Flask web server
- `pdf_extractor.py` - Dynamic PDF extraction
- `pdf_generator.py` - PDF output generation
- `pdf_parser.py` - Data structures
- `templates/index.html` - Web interface
