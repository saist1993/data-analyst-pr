"""Command-line interface using Typer.

Simple, clean CLI for interacting with the agent system.
"""
import typer
from rich import print as rprint
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from typing import Optional

from src.core.database import DatabaseRegistry
from src.core.orchestrator import run_request

app = typer.Typer(
    name="data-analyst",
    help="Autonomous AI agents for data analysis and visualization",
    add_completion=False
)
console = Console()



@app.command()
def analyze(
    question: str = typer.Argument(..., help="Natural language question to analyze"),
    user_id: str = typer.Option("alice", "--user", "-u", help="User ID"),
    db_id: str = typer.Option("sales_demo", "--database", "-d", help="Database ID"),
    show_sql: bool = typer.Option(True, "--show-sql/--hide-sql", help="Show SQL queries"),
    show_data: bool = typer.Option(False, "--show-data/--hide-data", help="Show data preview")
):
    """Analyze a question using AI agents and optionally create visualizations.

    Examples:
        analyze "What are the total sales by product category?"
        analyze "Show me the top 5 customers by revenue" --user bob
        analyze "What is the average order value?" --database sales_demo
    """
    try:
        console.print(Panel.fit(
            f"[bold cyan]Question:[/bold cyan] {question}\n"
            f"[dim]User: {user_id} | Database: {db_id}[/dim]",
            title="Analysis Request"
        ))

        # Run analysis
        analysis, viz, clarification = run_request(user_id, db_id, question)

        # Handle clarification needed
        if clarification:
            rprint(f"\n[yellow]Clarification Needed:[/yellow] {clarification}")
            raise typer.Exit(0)

        # Display results
        if analysis:
            # Build summary with validation status
            summary_text = f"[bold green]Summary:[/bold green]\n{analysis.summary}"

            if analysis.validation_status:
                if analysis.validation_status == "valid":
                    summary_text += "\n\n[dim green]✓ All validations passed[/dim green]"
                elif analysis.validation_status == "failed_validation":
                    summary_text += "\n\n[bold red]⚠ WARNING: Validation Failed[/bold red]"
                    if analysis.validation_errors:
                        summary_text += f"\n[yellow]{len(analysis.validation_errors)} validation issue(s) detected:[/yellow]"
                        for i, err in enumerate(analysis.validation_errors[:3], 1):  # Show first 3
                            summary_text += f"\n  {i}. {err.field}: {err.explanation[:80]}..."
                        if len(analysis.validation_errors) > 3:
                            summary_text += f"\n  ... and {len(analysis.validation_errors) - 3} more issues"
                elif analysis.validation_status == "error":
                    summary_text += "\n\n[red]✗ Analysis error[/red]"
                else:
                    summary_text += f"\n\n[dim]Validation: {analysis.validation_status}[/dim]"

            console.print(Panel(
                summary_text,
                title="Analysis Results"
            ))

            # Show SQL queries
            if show_sql and analysis.sql_queries:
                console.print("\n[bold cyan]SQL Queries Executed:[/bold cyan]")
                for i, query in enumerate(analysis.sql_queries, 1):
                    console.print(f"  [dim]{i}.[/dim] {query}")

            # Show data preview
            if show_data and analysis.data:
                console.print("\n[bold cyan]Data Preview:[/bold cyan]")
                if len(analysis.data) > 10:
                    console.print(f"  Showing first 10 of {len(analysis.data)} rows")
                    data_preview = analysis.data[:10]
                else:
                    data_preview = analysis.data

                # Create table
                if data_preview:
                    table = Table(show_header=True)
                    # Add columns
                    for key in data_preview[0].keys():
                        table.add_column(key, style="cyan")
                    # Add rows
                    for row in data_preview:
                        table.add_row(*[str(v) for v in row.values()])
                    console.print(table)

        # Display visualizations
        if viz:
            console.print(f"\n[bold green]Visualizations Created:[/bold green]")
            console.print(f"  {viz.caption}")
            for path in viz.image_paths:
                console.print(f"  [cyan]→[/cyan] {path}")

        console.print(f"\n[bold green]✓[/bold green] Analysis complete!\n")

    except KeyboardInterrupt:
        rprint("\n[yellow]Interrupted by user[/yellow]")
        raise typer.Exit(130)
    except Exception as e:
        rprint(f"\n[red]Error:[/red] {e}")
        import traceback
        if typer.confirm("Show full traceback?", default=False):
            traceback.print_exc()
        raise typer.Exit(1)


@app.command()
def visualize(
    data_file: str = typer.Argument(..., help="JSON file with analysis data"),
    chart_type: str = typer.Option("bar", "--type", "-t", help="Chart type: bar, line, or histogram"),
    x_column: Optional[str] = typer.Option(None, "--x", help="X-axis column name"),
    y_column: Optional[str] = typer.Option(None, "--y", help="Y-axis column name")
):
    """Create visualizations from analysis data (JSON file).

    This allows you to create charts from previously analyzed data or external data sources.

    Examples:
        visualize analysis.json --type bar --x category --y revenue
        visualize data.json --type line --x date --y sales --title "Monthly Sales"
    """
    try:
        import json
        from pathlib import Path
        from src.core.models import AnalysisResult
        from src.agents.visualization_agent import run_viz

        # Load data from JSON file
        data_path = Path(data_file)
        if not data_path.exists():
            rprint(f"[red]Error:[/red] File not found: {data_file}")
            raise typer.Exit(1)

        with open(data_path, 'r') as f:
            file_data = json.load(f)

        # Check if it's an AnalysisResult or raw data
        if isinstance(file_data, dict) and 'data' in file_data:
            # It's an AnalysisResult
            analysis = AnalysisResult(**file_data)
        elif isinstance(file_data, list):
            # It's raw data - create a minimal AnalysisResult
            if not x_column or not y_column:
                rprint("[red]Error:[/red] For raw data, you must specify --x and --y columns")
                raise typer.Exit(1)

            analysis = AnalysisResult(
                question="Visualization from file",
                summary="Visualizing data from file",
                sql_queries=[],
                chart_type=chart_type,
                x_column=x_column,
                y_column=y_column,
                data=file_data
            )
        else:
            rprint("[red]Error:[/red] Invalid data format. Expected AnalysisResult or array of objects.")
            raise typer.Exit(1)

        console.print(Panel.fit(
            f"[bold cyan]Creating {chart_type} chart[/bold cyan]\n"
            f"[dim]Data points: {len(analysis.data) if analysis.data else 0}[/dim]",
            title="Visualization"
        ))

        # Run visualization agent
        viz = run_viz(analysis)

        if viz:
            console.print(f"\n[bold green]Visualizations Created:[/bold green]")
            console.print(f"  {viz.caption}")
            for path in viz.image_paths:
                console.print(f"  [cyan]→[/cyan] {path}")
        else:
            rprint("[yellow]No visualizations created[/yellow]")

    except Exception as e:
        rprint(f"\n[red]Error:[/red] {e}")
        import traceback
        if typer.confirm("Show full traceback?", default=False):
            traceback.print_exc()
        raise typer.Exit(1)


@app.command()
def test():
    """Run a quick test to verify the system is working."""
    try:
        console.print("[bold cyan]Running system test...[/bold cyan]\n")

        # Test 1: Load config
        console.print("1. Loading configuration...")
        registry = DatabaseRegistry()
        console.print("   [green]✓[/green] Config loaded\n")

        # Test 2: Check schema
        console.print("2. Checking database schema...")
        from src.core.database import get_schema
        schema = get_schema("sales_demo", registry)
        console.print(f"   [green]✓[/green] Schema retrieved ({len(schema)} chars)\n")

        # Test 3: Simple query
        console.print("3. Testing SQL execution...")
        from src.core.database import execute_sql
        results = execute_sql("sales_demo", "SELECT COUNT(*) as count FROM customers", registry=registry)
        console.print(f"   [green]✓[/green] Query executed: {results}\n")

        # Test 4: Plotting
        console.print("4. Testing visualization...")
        from src.core import plotting
        test_data = [
            {"category": "A", "value": 10},
            {"category": "B", "value": 20},
            {"category": "C", "value": 15}
        ]
        path = plotting.plot_bar(test_data, "category", "value", "Test Chart")
        console.print(f"   [green]✓[/green] Chart created: {path}\n")

        console.print("[bold green]All tests passed![/bold green]")

    except Exception as e:
        rprint(f"\n[red]Test failed:[/red] {e}")
        import traceback
        traceback.print_exc()
        raise typer.Exit(1)


@app.command()
def list_databases():
    """List all available databases and their descriptions."""
    try:
        registry = DatabaseRegistry()

        table = Table(title="Available Databases", show_header=True)
        table.add_column("Database ID", style="cyan", no_wrap=True)
        table.add_column("Description", style="white")

        databases = registry.list_databases()
        for db_id, metadata in databases.items():
            description = metadata.get('description', 'No description')
            table.add_row(db_id, description)

        console.print(table)

    except Exception as e:
        rprint(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def list_users():
    """List all users and their database permissions."""
    try:
        registry = DatabaseRegistry()

        table = Table(title="User Permissions", show_header=True)
        table.add_column("User ID", style="cyan", no_wrap=True)
        table.add_column("Role", style="yellow")
        table.add_column("Allowed Databases", style="green")

        permissions = registry.list_user_permissions()
        for user_id, user_info in permissions.items():
            role = user_info.get('role', 'N/A')
            databases = ', '.join(user_info.get('databases', []))
            if not databases:
                databases = "[red]None[/red]"
            table.add_row(user_id, role, databases)

        console.print(table)

    except Exception as e:
        rprint(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def schema(
    db_id: str = typer.Argument("sales_demo", help="Database ID to inspect")
):
    """Show database schema (tables and columns)."""
    try:
        from src.core.database import get_schema

        schema_text = get_schema(db_id)

        console.print(Panel(
            schema_text,
            title=f"Schema: {db_id}",
            border_style="cyan"
        ))

    except Exception as e:
        rprint(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

def main():
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
