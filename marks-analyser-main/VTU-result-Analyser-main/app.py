import io

from typing import Tuple, Dict

import streamlit as st
import pandas as pd

from src.parse import parse_vtu_results
from src.analytics import (
    compute_student_status,
    compute_subject_statistics,
    compute_overall_metrics,
    build_excel_summary,
    build_pdf_summary,
)
import plotly.express as px


def _show_header():
    st.set_page_config(page_title="VTU Results Analyzer", page_icon="📊", layout="wide")

    # Global styles
    st.markdown(
        """
        <style>
        /* App background and typography */
        .main { padding: 1.5rem 2rem; }
        .stApp { background: #f7f9fc; }
        h1, h2, h3 { font-family: Inter, system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif; }
        .stMarkdown p { color: #1f2937; }

        /* KPI cards */
        .kpi-card {
            background: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 12px;
            padding: 16px 18px;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
        }
        .kpi-label { font-size: 12px; color: #6b7280; text-transform: uppercase; letter-spacing: .06em; }
        .kpi-value { font-size: 28px; font-weight: 700; color: #111827; }

        /* Tighten dataframe spacing */
        .stDataFrame { background: #ffffff; border-radius: 12px; }

        /* Hide Streamlit default footer */
        footer { visibility: hidden; height: 0; }
        #MainMenu { visibility: hidden; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("VTU Results Analyzer - Department Dashboard")
    st.caption("Upload VTU result CSV/Excel to get automated pass/fail and subject-wise analytics.")
    with open("data/sample_vtu_results.csv", "rb") as f:
        st.download_button(
            label="Download sample data (CSV)",
            data=f.read(),
            file_name="sample_vtu_results.csv",
            mime="text/csv",
        )


def _default_config() -> Dict:
    # Fixed configuration (settings menu removed)
    return {
        "min_total": 40,
        "min_external": 35,
        "result_col": "Result",
        "total_col": "Total",
        "external_col": "External",
        "rollno_col": "USN",
        "name_col": "Name",
        "subject_code_col": "Subject Code",
        "subject_name_col": "Subject Name",
        "semester_col": "Semester",
    }


def _aggregate_uploads(files) -> pd.DataFrame:
    frames = []
    for f in files:
        try:
            frames.append(parse_vtu_results(f))
        except Exception as exc:  # noqa: BLE001
            st.warning(f"Skipped {getattr(f, 'name', 'file')}: {exc}")
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def main():
    _show_header()
    config = _default_config()

    uploaded = st.file_uploader(
        "Upload VTU results file(s) (CSV, Excel, or PDF)", type=["csv", "xls", "xlsx", "pdf"], accept_multiple_files=True
    )
    
    # PDF-specific help
    if uploaded:
        pdf_files = [f for f in uploaded if getattr(f, 'name', '').lower().endswith('.pdf')]
        if pdf_files:
            st.info("📄 **PDF Upload Tips:**\n"
                   "• PDFs must contain tabular data (not scanned images)\n"
                   "• Tables should have clear headers and rows\n"
                   "• For scanned PDFs, convert to CSV/Excel first\n"
                   "• If processing fails, check the debug info below")
    if not uploaded:
        st.info("Upload one or more files to begin analysis. You can aggregate across sections/exams.")
        return

    df = _aggregate_uploads(uploaded)
    if df.empty:
        st.warning("No readable data found in uploaded files.")
        return

    # Optional filters
    st.subheader("Filters")
    subject_codes = sorted(df[config["subject_code_col"]].dropna().unique()) if config["subject_code_col"] in df.columns else []
    semesters = sorted(df[config["semester_col"]].dropna().unique()) if config["semester_col"] in df.columns else []

    sel_codes = st.multiselect("Subject codes", options=subject_codes, default=subject_codes)
    sel_sem = st.multiselect("Semesters", options=semesters, default=semesters)

    filtered = df.copy()
    if subject_codes:
        filtered = filtered[filtered[config["subject_code_col"]].isin(sel_codes)]
    if semesters:
        filtered = filtered[filtered[config["semester_col"]].isin(sel_sem)]

    st.subheader("Raw data preview")
    st.dataframe(filtered.head(50), use_container_width=True)

    # Compute analytics
    per_student = compute_student_status(
        df=filtered,
        rollno_col=config["rollno_col"],
        name_col=config["name_col"],
        result_col=config["result_col"],
        total_col=config["total_col"],
        external_col=config["external_col"],
        min_total=config["min_total"],
        min_external=config["min_external"],
    )

    per_subject = compute_subject_statistics(
        df=filtered,
        subject_code_col=config["subject_code_col"],
        subject_name_col=config["subject_name_col"],
        result_col=config["result_col"],
        total_col=config["total_col"],
        external_col=config["external_col"],
        min_total=config["min_total"],
        min_external=config["min_external"],
    )

    # Fix total students: count unique, non-empty USNs
    total_students = per_student['USN'].dropna().astype(str).str.strip().replace('', pd.NA).dropna().nunique() if 'USN' in per_student.columns else 0

    overall = compute_overall_metrics(per_student)

    # Styled summary card at the top
    avg_pass_pct = per_subject['Pass%'].mean() if not per_subject.empty and 'Pass%' in per_subject.columns else 0.0
    avg_appeared = per_subject['Appeared'].mean() if not per_subject.empty and 'Appeared' in per_subject.columns else 0.0
    st.markdown(
        f'''
        <div style="background: linear-gradient(90deg, #f0f4f8 60%, #e0e7ef 100%); border-radius: 18px; box-shadow: 0 2px 12px rgba(0,0,0,0.07); padding: 2rem 2.5rem 1.5rem 2.5rem; margin-bottom: 2.5rem; border: 1px solid #e5e7eb;">
            <h2 style="font-family: 'Segoe UI', 'Inter', Arial, sans-serif; color: #1a237e; font-weight: 700; margin-bottom: 1.2rem; letter-spacing: 0.01em;">📊 Quick Summary</h2>
            <div style="display: flex; flex-wrap: wrap; gap: 2.5rem; margin-bottom: 1.2rem;">
                <div style="flex: 1; min-width: 180px;">
                    <div style="font-size: 13px; color: #6b7280; text-transform: uppercase; letter-spacing: .06em;">Total Students</div>
                    <div style="font-size: 2.2rem; font-weight: 700; color: #0d47a1;">{total_students}</div>
                </div>
                <div style="flex: 1; min-width: 180px;">
                    <div style="font-size: 13px; color: #6b7280; text-transform: uppercase; letter-spacing: .06em;">Students with Backlogs</div>
                    <div style="font-size: 2.2rem; font-weight: 700; color: #b71c1c;">{overall['students_with_backlogs']}</div>
                </div>
                <div style="flex: 1; min-width: 180px;">
                    <div style="font-size: 13px; color: #6b7280; text-transform: uppercase; letter-spacing: .06em;">Overall Pass %</div>
                    <div style="font-size: 2.2rem; font-weight: 700; color: #388e3c;">{overall['overall_pass_percentage']:.2f}%</div>
                </div>
            </div>
            <div style="font-size: 1.1rem; color: #374151; margin-bottom: 0.7rem;">
                <b>Average Subject Pass %:</b> {avg_pass_pct:.2f}% &nbsp; | &nbsp; <b>Average Students per Subject:</b> {avg_appeared:.2f}
            </div>
            <div style="background: #e3f2fd; border-radius: 10px; padding: 1rem 1.2rem; color: #0d47a1; font-size: 1.08rem; margin-top: 0.7rem;">
                <b>Review:</b><br>
                Out of <b>{total_students}</b> students, <b>{overall['students_with_backlogs']}</b> have at least one backlog.<br>
                The overall pass percentage is <b>{overall['overall_pass_percentage']:.2f}%</b>.<br>
                On average, each subject has a pass rate of <b>{avg_pass_pct:.2f}%</b> and <b>{avg_appeared:.2f}</b> students appeared.<br>
                <span style="color:#374151;">Use the detailed tables below for per-student and per-subject breakdowns.</span>
            </div>
        </div>
        ''',
        unsafe_allow_html=True
    )

    # Result distribution and insights
    st.subheader("Result Distribution (Pass vs Fail)")
    # Clean and prepare data for pie chart
    pie_df = per_student.copy()
    pie_df = pie_df[pie_df['USN'].notnull() & (pie_df['USN'].astype(str).str.strip() != '')]
    pie_df = pie_df[pie_df['Status'].notnull() & (pie_df['Status'].astype(str).str.strip() != '')]
    # Always show both PASS and FAIL, even if one is zero
    status_order = ['PASS', 'FAIL']
    status_counts = pie_df['Status'].value_counts().reindex(status_order, fill_value=0).reset_index()
    status_counts.columns = ['Status', 'Count']
    total = status_counts['Count'].sum()
    status_counts['Percent'] = status_counts['Count'] / total * 100 if total else 0
    import plotly.graph_objects as go
    pie_colors = ["#16a34a" if s == "PASS" else "#dc2626" for s in status_counts["Status"]]
    fig = go.Figure(
        go.Pie(
            labels=status_counts["Status"],
            values=status_counts["Count"],
            hole=0.55,
            marker=dict(colors=pie_colors, line=dict(color="#fff", width=2)),
            textinfo="label+percent",
            textfont_size=18,
            pull=[0.08 if s == "FAIL" else 0 for s in status_counts["Status"]],
            insidetextorientation="radial",
        )
    )
    fig.update_layout(
        showlegend=False,
        margin=dict(t=30, b=30, l=10, r=10),
        annotations=[
            dict(
                text=f"<b>Total<br>{total}</b>",
                x=0.5, y=0.5, font_size=26, showarrow=False, font_color="#1a237e"
            )
        ],
        paper_bgcolor="#f7f9fc",
        plot_bgcolor="#f7f9fc",
    )
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(
        f"<div style='font-size:1.1rem; color:#374151; margin-top:0.5rem;'><b>Pass:</b> {status_counts[status_counts['Status']=='PASS']['Count'].values[0]} &nbsp;|&nbsp; <b>Fail:</b> {status_counts[status_counts['Status']=='FAIL']['Count'].values[0]} &nbsp;|&nbsp; <b>Pass %:</b> {status_counts[status_counts['Status']=='PASS']['Percent'].values[0]:.2f}% &nbsp;|&nbsp; <b>Fail %:</b> {status_counts[status_counts['Status']=='FAIL']['Percent'].values[0]:.2f}%</div>",
        unsafe_allow_html=True
    )


    st.subheader("Per-student status")
    st.dataframe(per_student, use_container_width=True)



    st.subheader("Individual Student Subject-wise Results")
    # Clean up columns to show only relevant info
    columns_to_exclude = [': 4MW23CS003', 'Announced/ Updated on', 'Internal', 'Internal\nMarks', 'Unnamed: 0']
    columns_to_show = [col for col in filtered.columns if col not in columns_to_exclude]
    usn_list = filtered['USN'].dropna().astype(str).str.strip().replace('', pd.NA).dropna().unique()
    for usn in usn_list:
        student_df = filtered[filtered['USN'] == usn]
        if student_df.empty:
            continue
        name = student_df['Name'].iloc[0] if 'Name' in student_df.columns and not student_df['Name'].isnull().all() else 'Unknown'
        sem = student_df['Semester'].iloc[0] if 'Semester' in student_df.columns and not student_df['Semester'].isnull().all() else 'N/A'
        with st.expander(f"USN: {usn} | Name: {name} | Semester: {sem}", expanded=False):
            try:
                st.dataframe(
                    student_df[columns_to_show],
                    use_container_width=True,
                    hide_index=True
                )
                # Show a clear summary for the student
                total_subjects = len(student_df)
                passed = (student_df['Result'].astype(str).str.upper().str.contains(r"PASS|PASSED|^P$")).sum() if 'Result' in student_df.columns else 'N/A'
                failed = total_subjects - passed if passed != 'N/A' else 'N/A'
                st.success(f"Summary: {passed} Passed / {failed} Failed out of {total_subjects} Subjects")
            except Exception as e:
                st.error(f"Error displaying data for USN {usn}: {e}")

    st.subheader("Complete Student Analysis")
    # Clean up per_student columns for clarity
    per_student_clean = per_student.copy()
    if 'Semester' in per_student_clean.columns:
        per_student_clean['Semester'] = per_student_clean['Semester'].replace(0, 'N/A')
    # Remove rows with empty or invalid USN
    if 'USN' in per_student_clean.columns:
        per_student_clean = per_student_clean[per_student_clean['USN'].notnull() & (per_student_clean['USN'].astype(str).str.strip() != '')]
    st.dataframe(per_student_clean, use_container_width=True, hide_index=True)

    st.subheader("Subject-wise statistics")
    st.dataframe(per_subject, use_container_width=True)

    # Exports
    st.subheader("Export")
    excel_bytes = build_excel_summary(raw=filtered, per_student=per_student, per_subject=per_subject)
    st.download_button(
        label="Download Excel Summary",
        data=excel_bytes,
        file_name="vtu-results-summary.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    # Failed students CSV
    failed_df = per_student[per_student["Status"] == "FAIL"]
    failed_csv = failed_df.to_csv(index=False).encode()
    st.download_button(
        label="Download Failed Students (CSV)",
        data=failed_csv,
        file_name="failed_students.csv",
        mime="text/csv",
    )

    # PDF summary
    pdf_bytes = build_pdf_summary(per_student=per_student, per_subject=per_subject, overall=overall)
    st.download_button(
        label="Download PDF Summary",
        data=pdf_bytes,
        file_name="vtu-results-summary.pdf",
        mime="application/pdf",
    )


if __name__ == "__main__":
    main()
