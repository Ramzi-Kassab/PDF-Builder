# Halliburton PDF Builder

A web application for viewing, editing, and generating PDF cutter layout documents. Upload original PDFs, modify Bill of Materials (BOM) and Cutter Layout data, and export to PDF or PowerPoint formats.

## Features

- **PDF Upload & Extraction**: Upload PDF documents and automatically extract header information, BOM data, blade layouts, and cutter positions
- **Interactive Editing**: Edit BOM entries, modify cutter assignments, and update header information through a user-friendly web interface
- **Dual View Modes**: Switch between Original BOM and Modified BOM views
- **Full Page Preview**: Preview the complete document layout before export
- **Multiple Export Formats**:
  - PDF generation with dynamic scaling
  - PowerPoint (PPTX) generation
  - JSON data export
- **Smart Filename Generation**: Automatic filename generation based on modifications (suffix, serial number)

## Technology Stack

- **Backend**: Python 3.10+, Flask
- **PDF Processing**: PyMuPDF (fitz)
- **PDF Generation**: Playwright (browser-based HTML-to-PDF)
- **PowerPoint Generation**: python-pptx
- **Frontend**: HTML5, CSS3, JavaScript, Tabulator.js

## Quick Start

### GitHub Codespaces (Recommended)

1. Click the green "Code" button on GitHub
2. Select "Open with Codespaces"
3. Wait for the environment to build
4. The application will start automatically on port 8080

### Local Installation

```bash
# Clone the repository
git clone https://github.com/your-username/PDF-Builder.git
cd PDF-Builder

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers (required for PDF generation)
playwright install chromium

# Run the application
python app.py
```

The application will be available at `http://localhost:8080`

## Project Structure

```
PDF-Builder/
├── app.py                  # Flask application and routes
├── pdf_extractor_fitz.py   # PDF data extraction using PyMuPDF
├── pdf_generator.py        # PDF generation using Playwright
├── ppt_generator.py        # PowerPoint generation
├── requirements.txt        # Python dependencies
├── templates/
│   ├── index.html          # Main web interface
│   └── pdf_template.html   # PDF export template
├── uploads/                # Uploaded PDF files (auto-created)
├── outputs/                # Generated files (auto-created)
└── .devcontainer/          # GitHub Codespaces configuration
```

## Usage

### Upload a PDF

1. Click "Choose File" or drag and drop a PDF onto the upload area
2. The application will extract all data from the PDF

### View Modes

- **Original BOM**: View the original extracted data (read-only header)
- **Modified BOM**: Edit and modify the data

### Edit Layout Tab

- Click on BOM items to modify cutter type, size, chamfer, and material
- Use the "Select Cutter MAT" dialog for detailed material selection
- Fill options allow applying changes to multiple positions

### Generate Output

- **Generate PDF**: Creates a PDF matching the Full Page view
- **Generate PPT**: Creates a PowerPoint presentation
- **Export JSON**: Exports raw data as JSON

### Filename Convention

| Scenario | Filename Format |
|----------|-----------------|
| No changes | `[MAT]-Ext.pdf` |
| Suffix added | `[MAT][SUFFIX].pdf` |
| SN changed | `[MAT]-SN[SN].pdf` |
| Both changed | `[MAT][SUFFIX]-SN[SN].pdf` |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Main web interface |
| `/upload` | POST | Upload and extract PDF data |
| `/generate` | POST | Generate PDF from data |
| `/generate-ppt` | POST | Generate PowerPoint from data |
| `/export-json` | POST | Export data as JSON |
| `/download/<filename>` | GET | Download generated file |

## Configuration

The application uses these default folders (auto-created):
- `uploads/` - Temporary storage for uploaded PDFs
- `outputs/` - Generated PDF, PPTX, and JSON files
- `originals/` - Backup of original uploaded files

Maximum upload size: 16MB

## Requirements

See `requirements.txt` for full list:
- Flask >= 2.0
- PyMuPDF (fitz) >= 1.23
- Playwright >= 1.40
- python-pptx >= 0.6
- Jinja2 >= 3.0

## License

This project is proprietary software for internal use.

## Support

For issues or questions, please contact the development team.
