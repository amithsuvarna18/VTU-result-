# VTU Results Analyzer

## Overview

VTU Results Analyzer is a Streamlit-based web application that allows departments to upload VTU result files (CSV, Excel, or PDF), analyze student performance, and generate insightful analytics and exports.

## Features

- Upload and analyze VTU result files in CSV, Excel, or PDF format.
- Automatic extraction and normalization of student and subject data.
- Visual dashboards: pass/fail distribution, subject-wise statistics, and per-student analysis.
- Downloadable summary reports in Excel and PDF.
- Modern, user-friendly interface with clear KPIs and insights.

## How It Works

1. **Upload Files:** Drag and drop or select your VTU result files.
2. **Data Processing:** The app parses and normalizes the data, handling missing columns and different formats.
3. **Analytics:** View quick summaries, result distributions, per-student and per-subject breakdowns.
4. **Export:** Download Excel and PDF summaries for record-keeping or sharing.

## Technologies Used

- **Python 3.12**
- **Streamlit** (for the web interface)
- **Pandas** (for data processing)
- **Plotly** (for interactive charts)
- **pdfplumber** (for PDF table extraction)
- **xlsxwriter** (for Excel export)
- **reportlab** (for PDF export)

## How to Run

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Start the app:
   ```
   streamlit run app.py
   ```
3. Open your browser to [d](http://localhost:5502)

## Screenshots

_(Add screenshots of your dashboard, charts, and exports here)_

## Project Structure

- `app.py` - Main Streamlit app
- `src/parse.py` - File parsing and normalization
- `src/analytics.py` - Analytics and summary functions
- `requirements.txt` - Python dependencies
- `data/` - Sample data files

## Customization & Extensibility

- Easily add new analytics or export formats.
- Update column mappings in `src/parse.py` for new result formats.

## Team & Acknowledgments


## to thhe apppliaction
--cd ~/Downloads/VTU-result-Analyser-main/miniproject
--source ../.venv/bin/activate
--streamlit run app.py --server.headless true --server.address localhost --server.port 8501

_(Add your name, team members, and any acknowledgments here)_
