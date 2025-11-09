"""
Simple Streamlit Web Interface for Data Analyst

A clean, straightforward interface to query databases with AI agents.
Shows summary, SQL, raw data, and visualizations.
"""

import streamlit as st
import pandas as pd
from pathlib import Path

from src.core.orchestrator import run_request
from src.core.database import DatabaseRegistry


# Page configuration
st.set_page_config(
    page_title="AI Data Analyst",
    page_icon="📊",
    layout="wide"
)

# Initialize database registry
@st.cache_resource
def get_registry():
    """Load database registry once and cache it."""
    return DatabaseRegistry()


def main():
    st.title("📊 AI Data Analyst")
    st.markdown("Ask questions about your data in natural language")

    # Get registry
    registry = get_registry()

    # Sidebar - Configuration
    st.sidebar.header("Configuration")

    # User selection
    users = list(registry.list_user_permissions().keys())
    selected_user = st.sidebar.selectbox(
        "Select User",
        users,
        help="Different users have access to different databases"
    )

    # Get allowed databases for selected user
    user_perms = registry.list_user_permissions()
    allowed_dbs = user_perms.get(selected_user, {}).get('databases', [])

    if not allowed_dbs:
        st.sidebar.warning(f"⚠️ User '{selected_user}' has no database access")
        selected_database = None
    else:
        # Database selection
        selected_database = st.sidebar.selectbox(
            "Select Database",
            allowed_dbs,
            help="Choose which database to query"
        )

    # Show database info
    if selected_database:
        db_metadata = registry.db_metadata.get(selected_database, {})
        description = db_metadata.get('description', 'No description available')
        st.sidebar.info(f"**Database**: {selected_database}\n\n{description}")

    st.sidebar.markdown("---")

    # Question input
    question = st.text_area(
        "Ask a Question",
        height=100,
        placeholder="e.g., What are the top 5 products by revenue?"
    )

    # Analyze button
    analyze_button = st.button("🔍 Analyze", type="primary", use_container_width=True)

    # Process query
    if analyze_button:
        if not question:
            st.warning("⚠️ Please enter a question")
        elif not selected_database:
            st.error("❌ Selected user has no database access")
        else:
            # Show spinner while processing
            with st.spinner(f"Analyzing question for {selected_user} on {selected_database}..."):
                try:
                    # Run the analysis
                    analysis, visualization, clarification = run_request(
                        user_id=selected_user,
                        db_id=selected_database,
                        question=question
                    )

                    # Handle clarification needed
                    if clarification:
                        st.warning(f"❓ **Clarification Needed**\n\n{clarification}")
                        return

                    # Display results
                    if analysis:
                        # 1. Summary Section
                        st.markdown("### 📝 Summary")
                        st.info(analysis.summary)

                        # 2. SQL Queries Section
                        if analysis.sql_queries:
                            st.markdown("### 💻 SQL Queries Used")
                            for i, sql_query in enumerate(analysis.sql_queries, 1):
                                with st.expander(f"Query {i}", expanded=(i == 1)):
                                    st.code(sql_query, language="sql")

                        # 3. Raw Data Section
                        if analysis.data:
                            st.markdown("### 📊 Raw Data Results")
                            with st.expander("View Data Table", expanded=False):
                                # Convert to DataFrame for better display
                                df = pd.DataFrame(analysis.data)
                                st.dataframe(
                                    df,
                                    use_container_width=True,
                                    hide_index=True
                                )

                                # Show row count
                                st.caption(f"Showing {len(analysis.data)} rows")

                                # Download button
                                csv = df.to_csv(index=False)
                                st.download_button(
                                    label="📥 Download as CSV",
                                    data=csv,
                                    file_name="query_results.csv",
                                    mime="text/csv"
                                )

                        # 4. Visualizations Section
                        if visualization and visualization.image_paths:
                            st.markdown("### 📈 Visualizations")
                            st.write(visualization.caption)

                            # Display all generated charts
                            for img_path in visualization.image_paths:
                                if Path(img_path).exists():
                                    st.image(img_path, use_container_width=True)
                                else:
                                    st.warning(f"⚠️ Image not found: {img_path}")

                        # Success message
                        st.success("✅ Analysis completed successfully!")

                    else:
                        st.error("❌ No analysis results returned")

                except PermissionError as e:
                    st.error(f"🚫 **Permission Denied**\n\n{str(e)}")

                except ValueError as e:
                    st.error(f"❌ **Error**\n\n{str(e)}")

                except Exception as e:
                    st.error(f"❌ **Unexpected Error**\n\n{str(e)}")
                    with st.expander("Show Error Details"):
                        import traceback
                        st.code(traceback.format_exc())

    # Footer
    st.sidebar.markdown("---")
    st.sidebar.markdown(
        """
        **About**

        AI-powered data analyst using:
        - Natural language queries
        - Automatic SQL generation
        - Smart visualizations
        - User permissions
        """
    )


if __name__ == "__main__":
    main()
