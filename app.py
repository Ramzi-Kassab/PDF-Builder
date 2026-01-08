"""
Halliburton PDF Generator Web Application
Upload original PDF, extract data, edit, and generate new PDF.
"""

from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
import os
import json
from werkzeug.utils import secure_filename
from pdf_generator import HalliburtonPDFGenerator
from pdf_extractor_fitz import extract_pdf_data as extract_pdf_fitz
from ppt_generator import HalliburtonPPTGenerator

# Get absolute path to project directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'uploads')
app.config['OUTPUT_FOLDER'] = os.path.join(BASE_DIR, 'outputs')
app.config['ORIGINALS_FOLDER'] = os.path.join(BASE_DIR, 'originals')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Ensure folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)
os.makedirs(app.config['ORIGINALS_FOLDER'], exist_ok=True)


def extract_pdf_data(pdf_path: str) -> dict:
    """Extract all data from uploaded PDF using PyMuPDF (fitz) extractor"""
    return extract_pdf_fitz(pdf_path)


@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle PDF upload and extract data"""

    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'File must be a PDF'}), 400

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    # Also copy to originals folder for comparison
    original_path = os.path.join(app.config['ORIGINALS_FOLDER'], filename)
    if not os.path.exists(original_path):
        import shutil
        shutil.copy(filepath, original_path)

    try:
        data = extract_pdf_data(filepath)
        # Store original filename (without .pdf) for later use
        data['original_filename'] = filename.rsplit('.', 1)[0]
        return jsonify({
            'success': True,
            'data': data,
            'filename': filename
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/generate', methods=['POST'])
def generate_pdf():
    """Generate PDF from provided data"""

    data = request.json

    if not data:
        return jsonify({'error': 'No data provided'}), 400

    try:
        header = data.get('header', {})

        # Generate PDF with the provided filename (no suffix added here)
        original_name = data.get('original_filename', header.get('mat_number', 'output'))
        output_filename = f"{original_name}.pdf"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

        # New generator accepts raw dict data directly
        generator = HalliburtonPDFGenerator()
        generator.generate(data, output_path)

        print(f"Generated PDF saved to: {output_path}")

        return jsonify({
            'success': True,
            'filename': output_filename,
            'download_url': f'/download/{output_filename}',
            'output_path': output_path
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/download/<filename>')
def download_file(filename):
    """Download generated PDF"""
    return send_from_directory(app.config['OUTPUT_FOLDER'], filename, as_attachment=True)


@app.route('/generate-ppt', methods=['POST'])
def generate_ppt():
    """Generate PowerPoint from provided data"""

    data = request.json

    if not data:
        return jsonify({'error': 'No data provided'}), 400

    try:
        # Generate PPT with original name + .pptx
        original_name = data.get('original_filename', data['header']['mat_number'])
        output_filename = f"{original_name}.pptx"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

        generator = HalliburtonPPTGenerator()
        generator.generate(data, output_path)

        print(f"Generated PPT saved to: {output_path}")

        return jsonify({
            'success': True,
            'filename': output_filename,
            'download_url': f'/download/{output_filename}',
            'output_path': output_path
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/export-json', methods=['POST'])
def export_json():
    """Export data as JSON"""
    data = request.json
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    output_filename = f"export_{data['header']['mat_number']}.json"
    output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
    
    with open(output_path, 'w') as f:
        json.dump(data, f, indent=2)
    
    return jsonify({
        'success': True,
        'filename': output_filename,
        'download_url': f'/download/{output_filename}'
    })


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8080)
