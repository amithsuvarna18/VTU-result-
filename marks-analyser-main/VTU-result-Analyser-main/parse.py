from __future__ import annotations

from typing import IO


import pandas as pd
import pdfplumber
from itertools import product
import io
import os


def _clean_table_rows(raw_table: list[list[str | None]]) -> list[list[str]]:
    """Clean raw table rows: strip cells, drop fully empty rows."""
    cleaned: list[list[str]] = []
    for row in raw_table:
        if row is None:
            continue
        normalized = [str(cell).strip() if cell is not None else "" for cell in row]
        if any(cell for cell in normalized):
            cleaned.append(normalized)
    return cleaned


def _pick_header_index(rows: list[list[str]]) -> int:
    """Pick the most reasonable header row index: the first row with the
    maximum count of non-empty cells."""
    if not rows:
        return 0
    non_empty_counts = [sum(1 for c in r if c) for r in rows]
    max_count = max(non_empty_counts)
    for idx, cnt in enumerate(non_empty_counts):
        if cnt == max_count:
            return idx
    return 0


def _drop_empty_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Drop columns that are entirely empty or all NaN after coercion."""
    if df.empty:
        return df
    drop_cols = []
    for col in df.columns:
        series = df[col]
        if series.isna().all() or (series.astype(str).str.strip() == "").all():
            drop_cols.append(col)
    return df.drop(columns=drop_cols) if drop_cols else df


def _extract_tables_from_pdf(uploaded) -> pd.DataFrame | None:
    """Try multiple pdfplumber strategies and page rotations to extract tables.

    Returns the concatenated DataFrame if any tables are found; otherwise None.
    """
    all_frames: list[pd.DataFrame] = []
    with pdfplumber.open(uploaded) as pdf:
        # Strategies inspired by pdfplumber table extraction options
        vertical_strategies = ["lines", "text", "explicit", "edges"]
        horizontal_strategies = ["lines", "text", "explicit", "edges"]
        # Try normal and rotated views
        rotations = [0, 90, 180, 270]

        for page_index, page in enumerate(pdf.pages):
            for angle in rotations:
                try:
                    pg = page if angle == 0 else page.rotate(angle)
                except Exception:  # noqa: BLE001
                    pg = page

                for v_strat, h_strat in product(vertical_strategies, horizontal_strategies):
                    try:
                        tables = pg.extract_tables(
                            table_settings={
                                "vertical_strategy": v_strat,
                                "horizontal_strategy": h_strat,
                                # more generous snap distance helps imperfect lines
                                "snap_tolerance": 3,
                                "join_tolerance": 3,
                                "edge_min_length": 3,
                                "min_words_vertical": 1,
                                "min_words_horizontal": 1,
                            }
                        )
                    except Exception:
                        tables = []

                    for table in tables or []:
                        cleaned = _clean_table_rows(table)
                        if len(cleaned) < 2:
                            continue
                        header_idx = _pick_header_index(cleaned[:3])  # look at first few rows for header
                        header = cleaned[header_idx]
                        body = cleaned[header_idx + 1 :]
                        if not body:
                            continue
                        # Ensure column count consistency by padding/truncation
                        col_count = len(header)
                        normalized_body = [
                            (row + [""] * (col_count - len(row)))[:col_count]
                            for row in body
                        ]
                        try:
                            df = pd.DataFrame(normalized_body, columns=header)
                        except Exception:
                            # Fallback to generic column names
                            df = pd.DataFrame(normalized_body)
                        if not df.empty:
                            df = _drop_empty_columns(df)
                            all_frames.append(df)

    if all_frames:
        return pd.concat(all_frames, ignore_index=True)
    return None


def _extract_with_camelot(uploaded) -> pd.DataFrame | None:
    try:
        import camelot  # type: ignore
    except Exception:
        return None
    try:
        data = uploaded.read()
        uploaded.seek(0)
        tmp_path = "_tmp_parse.pdf"
        with open(tmp_path, "wb") as f:
            f.write(data)
        frames: list[pd.DataFrame] = []
        for flavor in ["lattice", "stream"]:
            try:
                tables = camelot.read_pdf(tmp_path, pages="all", flavor=flavor)
                for t in tables:
                    df = t.df
                    if not df.empty:
                        # First row as header if it looks like one
                        header = df.iloc[0].tolist()
                        body = df.iloc[1:]
                        body.columns = header
                        frames.append(_drop_empty_columns(body))
            except Exception:
                continue
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        if frames:
            return pd.concat(frames, ignore_index=True)
    except Exception:
        return None
    return None


def _extract_with_tabula(uploaded) -> pd.DataFrame | None:
    try:
        import tabula  # type: ignore
    except Exception:
        return None
    try:
        data = uploaded.read()
        uploaded.seek(0)
        tmp_path = "_tmp_parse.pdf"
        with open(tmp_path, "wb") as f:
            f.write(data)
        try:
            dfs = tabula.read_pdf(tmp_path, pages="all", multiple_tables=True, lattice=True)
        except Exception:
            dfs = []
        frames: list[pd.DataFrame] = []
        for df in dfs or []:
            if not isinstance(df, pd.DataFrame) or df.empty:
                continue
            df = _drop_empty_columns(df)
            frames.append(df)
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        if frames:
            return pd.concat(frames, ignore_index=True)
    except Exception:
        return None
    return None


def _extract_with_ocr(uploaded) -> pd.DataFrame | None:
    """Very lightweight OCR fallback: convert PDF pages to images and try to
    split on whitespace to form rough tables. This is best-effort and may be
    noisy; intended only for scanned PDFs."""
    try:
        import pytesseract  # type: ignore
        from pdf2image import convert_from_bytes  # type: ignore
        import numpy as np  # type: ignore
        import re
    except Exception:
        return None

    try:
        data = uploaded.read()
        uploaded.seek(0)
        images = convert_from_bytes(data, dpi=200)
        frames: list[pd.DataFrame] = []
        for img in images:
            text = pytesseract.image_to_string(img)
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            # Try to detect header-like line (max tokens)
            if not lines:
                continue
            tokenized = [re.split(r"\s{2,}|\t|\s\|\s", ln) for ln in lines]
            tokenized = [[tok.strip() for tok in row if tok.strip()] for row in tokenized]
            if not tokenized:
                continue
            header_idx = _pick_header_index(tokenized[:5])
            header = tokenized[header_idx]
            body = [row for i, row in enumerate(tokenized) if i > header_idx and len(row) >= 2]
            if not body:
                continue
            col_count = len(header)
            normalized_body = [(row + [""] * (col_count - len(row)))[:col_count] for row in body]
            try:
                df = pd.DataFrame(normalized_body, columns=header)
            except Exception:
                df = pd.DataFrame(normalized_body)
            frames.append(_drop_empty_columns(df))
        if frames:
            return pd.concat(frames, ignore_index=True)
    except Exception:
        return None
    return None


def _read_file(uploaded) -> pd.DataFrame:
    name = getattr(uploaded, "name", "").lower()
    if name.endswith(".csv"):
        return pd.read_csv(uploaded)
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return pd.read_excel(uploaded)
    if name.endswith(".pdf"):
        uploaded.seek(0)
        try:
            # 1) Native pdfplumber multi-strategy
            df = _extract_tables_from_pdf(uploaded)
            if df is not None and not df.empty:
                return df
            # 2) Camelot
            uploaded.seek(0)
            df = _extract_with_camelot(uploaded)
            if df is not None and not df.empty:
                return df
            # 3) Tabula
            uploaded.seek(0)
            df = _extract_with_tabula(uploaded)
            if df is not None and not df.empty:
                return df
            # 4) OCR fallback
            uploaded.seek(0)
            df = _extract_with_ocr(uploaded)
            if df is not None and not df.empty:
                return df
            # Save diagnostics
            import streamlit as st
            st.error("❌ PDF Processing Failed")
            st.write("No usable tables were found after trying multiple engines (pdfplumber, Camelot, Tabula, OCR).")
            st.write("• If this is a scanned PDF, ensure good image quality or convert to CSV/Excel.")
            st.write("• For ruled tables, installing Java (for Tabula) and Ghostscript (for Camelot) improves results.")
            raise ValueError("No tables found in PDF file.")
        except Exception as e:  # noqa: BLE001
            import streamlit as st
            st.error(f"❌ PDF Processing Error: {e}")
            st.write("**Troubleshooting tips:**")
            st.write("• Ensure the PDF contains tabular data (not just images)")
            st.write("• Try converting the PDF to CSV/Excel first")
            st.write("• Check if the PDF is password-protected")
            raise
    # Try CSV then Excel fallbacks
    try:
        uploaded.seek(0)
        return pd.read_csv(uploaded)
    except Exception:
        uploaded.seek(0)
        return pd.read_excel(uploaded)


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    import streamlit as st
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    st.info(f"Extracted columns: {list(df.columns)}")
    # Map common alternative column names to expected ones
    col_map = {
        'Roll No': 'USN',
        'RollNo': 'USN',
        'Roll_Number': 'USN',
        'Student Name': 'Name',
        'Student_Name': 'Name',
        'SubjectCode': 'Subject Code',
        'Subject_Name': 'Subject Name',
        'Sem': 'Semester',
        'Ext': 'External',
        'Tot': 'Total',
        'ResultStatus': 'Result',
        'University Seat Number': 'USN',
        'Subject\nCode': 'Subject Code',
        'External\nMarks': 'External',
        'Internal\nMarks': 'Internal',
        # PDF-specific variations
        'USN': 'USN',
        'Name': 'Name',
        'Subject Code': 'Subject Code',
        'Subject Name': 'Subject Name',
        'Semester': 'Semester',
        'External': 'External',
        'Total': 'Total',
        'Result': 'Result',
        'Internal': 'Internal',
        # Common VTU variations
        'University Seat No': 'USN',
        'Seat Number': 'USN',
        'Reg No': 'USN',
        'Registration No': 'USN',
        'Student': 'Name',
        'Subject': 'Subject Name',
        'Sub Code': 'Subject Code',
        'Marks': 'Total',
        'External Marks': 'External',
        'Internal Marks': 'Internal',
        'Status': 'Result',
        'Grade': 'Result',
    }
    # Also handle columns with actual newlines (not just escaped)
    df.rename(columns={k: v for k, v in col_map.items() if k in df.columns}, inplace=True)
    df.rename(columns={c: c.replace('\n', ' ').replace('\r', ' ').replace('  ', ' ').strip() for c in df.columns}, inplace=True)
    # After cleaning, map again for any columns that now match
    df.rename(columns={k: v for k, v in col_map.items() if k in df.columns}, inplace=True)
    df.rename(columns={k: v for k, v in col_map.items() if k in df.columns}, inplace=True)
    # Fill missing columns with default values so analysis can proceed
    required = ['USN', 'Name', 'Subject Code', 'Subject Name', 'Semester', 'External', 'Total', 'Result']
    missing = [col for col in required if col not in df.columns]
    if missing:
        st.sidebar.warning(f"Missing required columns: {missing}. Filling with default values.")
        for col in missing:
            if col == 'Semester':
                df[col] = 0  # or any default semester value
            elif col == 'Name':
                df[col] = 'Unknown'
            else:
                df[col] = ''
    # Convert relevant columns to numeric if they exist
    for col in ['External', 'Total', 'Internal']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df


def parse_vtu_results(uploaded: IO[bytes]) -> pd.DataFrame:
    """Parse VTU results file into a normalized DataFrame.

    The function is resilient to column name differences; downstream
    functions accept configurable column names.
    """
    df = _read_file(uploaded)
    df = _normalize_columns(df)
    return df



