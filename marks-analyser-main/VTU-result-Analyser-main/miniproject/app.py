import io
import os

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
# plotly.graph_objects is used for the pie chart; avoid unused imports


def _show_header() -> bool:
    st.set_page_config(
        page_title="VTU Results Analyzer",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Theme toggle in the sidebar
    st.sidebar.markdown("## Theme")
    dark_mode = st.sidebar.checkbox("🌙 Dark mode", value=False, help="Enable dark theme for the app")

    # Enhanced global styles with modern design and theme variables
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

        :root {{
            --bg: #f8fafc;
            --app-bg: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            --card-bg: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
            --panel-bg: rgba(255,255,255,0.95);
            --text: #0f172a;
            --muted: #64748b;
            --kpi-pass: #10b981;
            --kpi-fail: #ef4444;
            --kpi-total: #3b82f6;
            --border: #e2e8f0;
            --shadow: rgba(0,0,0,0.08);
            --scroll-track: #f1f5f9;
        }}

        [data-theme="dark"] {{
            --bg: #0b1220;
            --app-bg: linear-gradient(135deg, #0f172a 0%, #0b1220 100%);
            --card-bg: linear-gradient(135deg, #0f172a 0%, #071028 100%);
            --panel-bg: rgba(6, 10, 15, 0.7);
            --text: #e6eef8;
            --muted: #9aa6b2;
            --kpi-pass: #16a34a;
            --kpi-fail: #f87171;
            --kpi-total: #60a5fa;
            --border: rgba(255,255,255,0.06);
            --shadow: rgba(2,6,23,0.6);
            --scroll-track: #071025;
        }}

        body, .stApp {{ background: var(--bg) !important; color: var(--text) !important; font-family: 'Inter', sans-serif; }}

        .main {{ padding: 2rem 3rem; background: var(--app-bg); min-height: 100vh; }}
        .stApp {{ background: transparent; }}

        h1,h2,h3,h4,h5,h6 {{ color: var(--text); font-weight: 600; margin-bottom: 1rem; }}
        .stMarkdown p {{ color: var(--muted); font-size: 1.1rem; line-height: 1.6; }}

        .header-container {{
            background: var(--panel-bg);
            backdrop-filter: blur(8px);
            border-radius: 20px;
            padding: 2.5rem;
            margin-bottom: 2rem;
            box-shadow: 0 20px 40px var(--shadow);
            border: 1px solid var(--border);
        }}

        .header-title {{
            font-size: 3rem;
            font-weight: 700;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 0.5rem;
        }}

        .header-subtitle {{ font-size: 1.2rem; color: var(--muted); font-weight: 400; }}

        .kpi-card {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 16px; padding: 24px; box-shadow: 0 10px 25px var(--shadow); transition: transform 0.3s ease, box-shadow 0.3s ease; text-align: center; }}
        .kpi-card:hover {{ transform: translateY(-5px); box-shadow: 0 20px 40px var(--shadow); }}
        .kpi-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.1em; font-weight: 600; margin-bottom: 8px; }}
        .kpi-value {{ font-size: 2.5rem; font-weight: 700; margin: 0; }}
        .kpi-value.pass {{ color: var(--kpi-pass); }}
        .kpi-value.fail {{ color: var(--kpi-fail); }}
        .kpi-value.total {{ color: var(--kpi-total); }}

        .stDataFrame {{ background: var(--panel-bg); border-radius: 12px; box-shadow: 0 4px 6px var(--shadow); border: 1px solid var(--border); }}

        .stButton>button {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 8px; padding: 12px 24px; font-weight: 600; transition: all 0.3s ease; }}
        .stButton>button:hover {{ transform: translateY(-2px); box-shadow: 0 10px 20px rgba(102, 126, 234, 0.3); }}

        .uploadedFile {{ border-radius: 8px; border: 2px dashed #667eea; }}
        .streamlit-expanderHeader {{ background: var(--panel-bg); border-radius: 8px; border: 1px solid var(--border); }}

        footer {{ visibility: hidden; }}
        #MainMenu {{ visibility: hidden; }}

        ::-webkit-scrollbar {{ width: 8px; }}
        ::-webkit-scrollbar-track {{ background: var(--scroll-track); }}
        ::-webkit-scrollbar-thumb {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 4px; }}
        ::-webkit-scrollbar-thumb:hover {{ background: linear-gradient(135deg, #5a67d8 0%, #6b46c1 100%); }}

        @keyframes fadeIn {{ from {{ opacity: 0; transform: translateY(20px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        .fade-in {{ animation: fadeIn 0.6s ease-out; }}

        .stSuccess {{ background: #d1fae5; border-color: var(--kpi-pass); }}
        .stWarning {{ background: #fef3c7; border-color: #f59e0b; }}
        .stError {{ background: #fee2e2; border-color: var(--kpi-fail); }}
        </style>

        <script>
        // Apply data-theme attribute based on Python-side toggle
        (function() {{
            try {{
                var dark = {str(dark_mode).lower()};
                if (dark) {{
                    document.documentElement.setAttribute('data-theme', 'dark');
                }} else {{
                    document.documentElement.removeAttribute('data-theme');
                }}
            }} catch (e) {{ console.error(e); }}
        }})();
        </script>
        """,
        unsafe_allow_html=True,
    )

    # Custom header with enhanced design
    st.markdown(
        """
        <div class="header-container fade-in">
            <div class="header-title">🎓 VTU Results Analyzer</div>
            <div class="header-subtitle">Department Dashboard for Automated Pass/Fail Analytics</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    return dark_mode

    # Sample data download with better styling
    sample_file_path = "data/sample_vtu_results.csv"
    if os.path.exists(sample_file_path):
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            with open(sample_file_path, "rb") as f:
                st.download_button(
                    label="📥 Download Sample Data (CSV)",
                    data=f.read(),
                    file_name="sample_vtu_results.csv",
                    mime="text/csv",
                    help="Download sample VTU results data to test the analyzer"
                )
    else:
        st.info("💡 **Getting Started:** Upload your VTU results files (CSV, Excel, or PDF) to begin analysis.")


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
    dark_mode = _show_header()
    config = _default_config()

    # Enhanced file uploader section
    st.markdown("### 📤 Upload Your Results")
    uploaded = st.file_uploader(
        "Choose VTU results file(s) (CSV, Excel, or PDF)",
        type=["csv", "xls", "xlsx", "pdf"],
        accept_multiple_files=True,
        help="Upload one or more VTU result files. Supports CSV, Excel (.xls/.xlsx), and PDF formats."
    )

    # Enhanced PDF help section
    if uploaded:
        pdf_files = [f for f in uploaded if getattr(f, 'name', '').lower().endswith('.pdf')]
        if pdf_files:
            with st.expander("📄 PDF Processing Tips", expanded=False):
                st.markdown("""
                **For best results with PDF files:**
                - Ensure PDFs contain clear tabular data (not scanned images)
                - Tables should have distinct headers and data rows
                - If processing fails, try converting PDF to CSV/Excel first
                - Scanned PDFs may require OCR processing (slower)
                """)

    if not uploaded:
        # Enhanced welcome section
        st.markdown(
            """
            <div style="text-align: center; padding: 3rem 2rem; background: rgba(255,255,255,0.9); border-radius: 16px; margin: 2rem 0;">
                <div style="font-size: 4rem; margin-bottom: 1rem;">📊</div>
                <h3 style="color: #1e293b; margin-bottom: 1rem;">Ready to Analyze VTU Results?</h3>
                <p style="color: #64748b; font-size: 1.1rem; margin-bottom: 2rem;">
                    Upload your VTU result files above to get instant insights on student performance,
                    pass/fail distributions, and subject-wise analytics.
                </p>
                <div style="display: flex; justify-content: center; gap: 1rem; flex-wrap: wrap;">
                    <div style="background: #e0f2fe; padding: 1rem; border-radius: 8px; border-left: 4px solid #0284c7;">
                        <strong>Supported Formats:</strong> CSV, Excel, PDF
                    </div>
                    <div style="background: #f0fdf4; padding: 1rem; border-radius: 8px; border-left: 4px solid #16a34a;">
                        <strong>Features:</strong> Automated analysis, visual dashboards, exports
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    df = _aggregate_uploads(uploaded)
    # Preserve original extracted columns for debug display
    original_columns = list(df.columns) if not df.empty else []
    if df.empty:
        st.warning("No readable data found in uploaded files.")
        return

    # Enhanced filters section
    with st.expander("🔍 Filter & Customize Analysis", expanded=True):
        col1, col2 = st.columns(2)

        with col1:
            subject_codes = sorted(df[config["subject_code_col"]].dropna().unique()) if config["subject_code_col"] in df.columns else []
            sel_codes = st.multiselect(
                "📚 Select Subject Codes",
                options=subject_codes,
                default=subject_codes,
                help="Choose specific subjects to analyze"
            )

        with col2:
            semesters = sorted(df[config["semester_col"]].dropna().unique()) if config["semester_col"] in df.columns else []
            sel_sem = st.multiselect(
                "📅 Select Semesters",
                options=semesters,
                default=semesters,
                help="Choose specific semesters to analyze"
            )

    filtered = df.copy()
    # Apply filters only when the user has selected specific values
    if sel_codes:
        filtered = filtered[filtered[config["subject_code_col"]].isin(sel_codes)]
    if sel_sem:
        filtered = filtered[filtered[config["semester_col"]].isin(sel_sem)]

    # Enhanced data preview and debug info
    col1, col2 = st.columns([3, 1])

    with col1:
        st.markdown("### 📋 Data Preview")
        with st.expander("View Raw Data (First 50 rows)", expanded=False):
            st.dataframe(filtered.head(50), use_container_width=True)

    with col2:
        with st.expander("🔍 Debug Info", expanded=False):
            st.markdown("**Extracted Columns:**")
            st.code("\n".join(original_columns), language="text")
            st.markdown(f"**Total Columns:** {len(original_columns)}")
            st.markdown(f"**Filtered Columns:** {len(filtered.columns)}")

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

    # Enhanced summary dashboard
    avg_pass_pct = per_subject['Pass%'].mean() if not per_subject.empty and 'Pass%' in per_subject.columns else 0.0
    avg_appeared = per_subject['Appeared'].mean() if not per_subject.empty and 'Appeared' in per_subject.columns else 0.0

    st.markdown("### 📊 Analysis Dashboard")

    # KPI Cards in a responsive grid
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">👥 Total Students</div>
                <div class="kpi-value total">{total_students}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col2:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">⚠️ Students with Backlogs</div>
                <div class="kpi-value fail">{overall['students_with_backlogs']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col3:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">✅ Overall Pass %</div>
                <div class="kpi-value pass">{overall['overall_pass_percentage']:.1f}%</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Enhanced insights section
    with st.expander("📈 Detailed Insights", expanded=True):
        st.markdown(
            f"""
            <div style="background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%); border-radius: 12px; padding: 1.5rem; border-left: 4px solid #0ea5e9;">
                <h4 style="color: #0c4a6e; margin-bottom: 1rem;">📋 Summary Report</h4>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem;">
                    <div style="background: white; padding: 1rem; border-radius: 8px; border: 1px solid #e0f2fe;">
                        <strong style="color: #0369a1;">Total Students Analyzed:</strong> {total_students}
                    </div>
                    <div style="background: white; padding: 1rem; border-radius: 8px; border: 1px solid #e0f2fe;">
                        <strong style="color: #dc2626;">Students with Backlogs:</strong> {overall['students_with_backlogs']}
                    </div>
                    <div style="background: white; padding: 1rem; border-radius: 8px; border: 1px solid #e0f2fe;">
                        <strong style="color: #16a34a;">Overall Pass Rate:</strong> {overall['overall_pass_percentage']:.1f}%
                    </div>
                    <div style="background: white; padding: 1rem; border-radius: 8px; border: 1px solid #e0f2fe;">
                        <strong style="color: #7c3aed;">Avg Subject Pass Rate:</strong> {avg_pass_pct:.1f}%
                    </div>
                </div>
                <div style="margin-top: 1rem; padding: 1rem; background: rgba(255,255,255,0.8); border-radius: 8px;">
                    <strong style="color: #374151;">Analysis Overview:</strong><br>
                    Out of <strong>{total_students}</strong> students analyzed, <strong>{overall['students_with_backlogs']}</strong> have at least one backlog.
                    The overall pass percentage stands at <strong>{overall['overall_pass_percentage']:.1f}%</strong>.
                    Subjects show an average pass rate of <strong>{avg_pass_pct:.1f}%</strong> with <strong>{avg_appeared:.1f}</strong> students per subject on average.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Enhanced result distribution visualization
    st.markdown("### 📈 Result Distribution")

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

    col1, col2 = st.columns([2, 1])

    with col1:
        import plotly.graph_objects as go
        pie_colors = ["#10b981" if s == "PASS" else "#ef4444" for s in status_counts["Status"]]
        fig = go.Figure(
            go.Pie(
                labels=status_counts["Status"],
                values=status_counts["Count"],
                hole=0.6,
                marker=dict(colors=pie_colors, line=dict(color="#ffffff", width=3)),
                textinfo="label+percent",
                textfont_size=16,
                pull=[0.05 if s == "FAIL" else 0 for s in status_counts["Status"]],
                insidetextorientation="radial",
            )
        )
        fig.update_layout(
            showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5),
            margin=dict(t=50, b=100, l=50, r=50),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(size=14),
            annotations=[
                dict(
                    text=f"<b>{total}</b><br><span style='font-size:12px;'>Total Students</span>",
                    x=0.5, y=0.5, font_size=20, showarrow=False, font_color="#1e293b"
                )
            ],
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("#### 📊 Statistics")
        for _, row in status_counts.iterrows():
            color = "🟢" if row['Status'] == "PASS" else "🔴"
            st.markdown(
                f"""
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; background: {'#f0fdf4' if row['Status'] == 'PASS' else '#fef2f2'}; border-radius: 8px; margin-bottom: 0.5rem;">
                    <span style="font-weight: 600;">{color} {row['Status']}</span>
                    <span style="font-size: 1.2rem; font-weight: 700;">{int(row['Count'])}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.markdown(
            f"""
            <div style="padding: 1rem; background: #f8fafc; border-radius: 8px; border-left: 4px solid #3b82f6;">
                <div style="font-size: 0.9rem; color: #64748b; margin-bottom: 0.5rem;">Pass Rate</div>
                <div style="font-size: 1.5rem; font-weight: 700; color: #1e293b;">{status_counts[status_counts['Status']=='PASS']['Percent'].values[0]:.1f}%</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


    # Enhanced student analysis sections
    tab1, tab2, tab3, tab4 = st.tabs(["👤 Student Status", "📚 Individual Results", "📊 Complete Analysis", "📖 Subject Statistics"])

    with tab1:
        st.markdown("#### 👥 Per-Student Status Overview")
        st.dataframe(per_student, use_container_width=True)

    with tab2:
        st.markdown("#### 📚 Individual Student Subject-wise Results")
        # Clean up columns to show only relevant info
        columns_to_exclude = [': 4MW23CS003', 'Announced/ Updated on', 'Internal', 'Internal\nMarks', 'Unnamed: 0']
        columns_to_show = [col for col in filtered.columns if col not in columns_to_exclude]
        usn_list = filtered['USN'].dropna().astype(str).str.strip().replace('', pd.NA).dropna().unique()

        # Search and filter functionality
        col1, col2 = st.columns([3, 1])
        with col1:
            search_usn = st.text_input("🔍 Search by USN", placeholder="Enter USN to filter results...")
        with col2:
            show_all = st.checkbox("Show All Students", value=False)

        # Filter USN list based on search
        if search_usn:
            usn_list = [usn for usn in usn_list if search_usn.upper() in str(usn).upper()]

        if not show_all and len(usn_list) > 10:
            st.info(f"Showing first 10 students. Use search to find specific students or check 'Show All Students'.")
            usn_list = usn_list[:10]

        for usn in usn_list:
            student_df = filtered[filtered['USN'] == usn]
            if student_df.empty:
                continue
            name = student_df['Name'].iloc[0] if 'Name' in student_df.columns and not student_df['Name'].isnull().all() else 'Unknown'
            sem = student_df['Semester'].iloc[0] if 'Semester' in student_df.columns and not student_df['Semester'].isnull().all() else 'N/A'

            # Calculate student stats
            total_subjects = len(student_df)
            passed = (student_df['Result'].astype(str).str.upper().str.contains(r"PASS|PASSED|^P$")).sum() if 'Result' in student_df.columns else 0
            failed = total_subjects - passed
            pass_rate = (passed / total_subjects * 100) if total_subjects > 0 else 0

            # Color coding based on performance
            if pass_rate == 100:
                status_color = "#10b981"
                status_icon = "✅"
            elif pass_rate >= 50:
                status_color = "#f59e0b"
                status_icon = "⚠️"
            else:
                status_color = "#ef4444"
                status_icon = "❌"

            with st.expander(f"{status_icon} USN: {usn} | Name: {name} | Semester: {sem} | Pass Rate: {pass_rate:.1f}%", expanded=False):
                try:
                    st.dataframe(
                        student_df[columns_to_show],
                        use_container_width=True,
                        hide_index=True
                    )
                    # Enhanced summary with color coding
                    st.markdown(
                        f"""
                        <div style="background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); border-radius: 8px; padding: 1rem; border-left: 4px solid {status_color};">
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <div>
                                    <strong>Performance Summary:</strong> {passed} Passed / {failed} Failed out of {total_subjects} subjects
                                </div>
                                <div style="font-size: 1.2rem; font-weight: 700; color: {status_color};">
                                    {pass_rate:.1f}% Pass Rate
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                except Exception as e:
                    st.error(f"Error displaying data for USN {usn}: {e}")

    with tab3:
        st.markdown("#### 📊 Complete Student Analysis")
        # Clean up per_student columns for clarity
        per_student_clean = per_student.copy()
        if 'Semester' in per_student_clean.columns:
            per_student_clean['Semester'] = per_student_clean['Semester'].replace(0, 'N/A')
        # Remove rows with empty or invalid USN
        if 'USN' in per_student_clean.columns:
            per_student_clean = per_student_clean[per_student_clean['USN'].notnull() & (per_student_clean['USN'].astype(str).str.strip() != '')]
        st.dataframe(per_student_clean, use_container_width=True, hide_index=True)

    with tab4:
        st.markdown("#### 📖 Subject-wise Statistics")
        st.dataframe(per_subject, use_container_width=True)

    # Enhanced export section
    st.markdown("### 💾 Export Results")
    st.markdown("Download your analysis results in various formats:")

    col1, col2, col3 = st.columns(3)

    with col1:
        excel_bytes = build_excel_summary(raw=filtered, per_student=per_student, per_subject=per_subject)
        st.download_button(
            label="📊 Excel Summary",
            data=excel_bytes,
            file_name="vtu-results-summary.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            help="Complete analysis with multiple sheets"
        )

    with col2:
        # Failed students CSV
        failed_df = per_student[per_student["Status"] == "FAIL"]
        failed_csv = failed_df.to_csv(index=False).encode()
        st.download_button(
            label="❌ Failed Students (CSV)",
            data=failed_csv,
            file_name="failed_students.csv",
            mime="text/csv",
            help="List of students who failed"
        )

    with col3:
        # PDF summary
        pdf_bytes = build_pdf_summary(per_student=per_student, per_subject=per_subject, overall=overall)
        st.download_button(
            label="📄 PDF Summary",
            data=pdf_bytes,
            file_name="vtu-results-summary.pdf",
            mime="application/pdf",
            help="Professional PDF report"
        )

    # Additional export options
    with st.expander("📤 More Export Options", expanded=False):
        col1, col2 = st.columns(2)

        with col1:
            # All students CSV
            all_students_csv = per_student.to_csv(index=False).encode()
            st.download_button(
                label="👥 All Students (CSV)",
                data=all_students_csv,
                file_name="all_students.csv",
                mime="text/csv",
                help="Complete student analysis data"
            )

        with col2:
            # Subject statistics CSV
            subject_csv = per_subject.to_csv(index=False).encode()
            st.download_button(
                label="📚 Subject Statistics (CSV)",
                data=subject_csv,
                file_name="subject_statistics.csv",
                mime="text/csv",
                help="Subject-wise performance data"
            )


if __name__ == "__main__":
    main()
