#!/usr/bin/env python3
"""
Startup script for PDF Builder application.
Handles initial setup and launches the Flask server.
"""

import os
import sys
import subprocess


def check_playwright():
    """Check if Playwright browsers are installed."""
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            # Try to get browser executable path
            p.chromium.executable_path
        return True
    except Exception:
        return False


def install_playwright_browsers():
    """Install Playwright browsers."""
    print("Installing Playwright browsers...")
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
    print("Playwright browsers installed successfully!")


def main():
    """Main entry point."""
    # Check and install Playwright if needed
    if not check_playwright():
        print("Playwright browsers not found.")
        install_playwright_browsers()

    # Import and run the Flask app
    from app import app

    # Get port from environment or use default
    port = int(os.environ.get('PORT', 8080))
    host = os.environ.get('HOST', '0.0.0.0')
    debug = os.environ.get('DEBUG', 'true').lower() == 'true'

    print(f"Starting PDF Builder on http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    main()
