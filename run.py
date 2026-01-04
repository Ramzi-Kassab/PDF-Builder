#!/usr/bin/env python3
"""
Halliburton PDF Generator - Quick Start
Run this file to start the application
"""

import subprocess
import sys
import os

def install_requirements():
    """Install required packages"""
    print("Installing requirements...")
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'])

def start_app():
    """Start the Flask application"""
    print("\n🚀 Starting Halliburton PDF Generator...")
    print("📂 Upload your Halliburton BOM/CL PDF files")
    print("🌐 Open: http://localhost:5000")
    print("⚡ Ready for PDFs with 39-121+ cutters")
    print("\n" + "="*50)
    
    os.system("python app.py")

if __name__ == "__main__":
    try:
        # Try to start directly
        start_app()
    except ImportError as e:
        print(f"Missing dependency: {e}")
        print("Installing requirements...")
        install_requirements()
        start_app()
