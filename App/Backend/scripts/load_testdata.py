#!/usr/bin/env python3
# MAX_LINES_IGNORE - Approved exemption for setup/data scripts
"""
Test Data Import for Adventskalender-Tombola 2025

This script automatically imports test data from testdata_2025.sql
and provides additional features like validation and status output.

Usage:
    python load_testdata.py                  # Import with default DB
    python load_testdata.py --validate       # Only validate, do not import
    python load_testdata.py --clear          # Only delete, do not import
    python load_testdata.py --db custom.db   # Custom DB file
"""

import sys
import argparse
import sqlite3
from pathlib import Path


class Colors:
    """ANSI Color codes for beautiful terminal output."""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def print_header(text):
    """Print a header block."""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'=' * 80}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(80)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'=' * 80}{Colors.ENDC}\n")


def print_success(text):
    """Print a success message."""
    print(f"{Colors.OKGREEN}✓ {text}{Colors.ENDC}")


def print_info(text):
    """Print an info message."""
    print(f"{Colors.OKCYAN}ℹ {text}{Colors.ENDC}")


def print_warning(text):
    """Print a warning message."""
    print(f"{Colors.WARNING}⚠ {text}{Colors.ENDC}")


def print_error(text):
    """Print an error message."""
    print(f"{Colors.FAIL}✗ {text}{Colors.ENDC}")


def get_db_path(custom_db=None):
    """Retrieve the database file path."""
    if custom_db:
        return Path(custom_db)
    
    # Default: instance/database.db
    db_path = Path(__file__).parent.parent / 'instance' / 'database.db'
    
    if not db_path.exists():
        # Fallback: app.db in the parent directory
        db_path = Path(__file__).parent.parent / 'app.db'
    
    return db_path


def get_sql_path():
    """Retrieve the path to the SQL file."""
    return Path(__file__).parent / 'testdata_2025.sql'


def check_prerequisites():
    """Check if all prerequisites are met."""
    print_info("Checking prerequisites...")
    
    sql_path = get_sql_path()
    if not sql_path.exists():
        print_error(f"SQL file not found: {sql_path}")
        print_info("Please make sure testdata_2025.sql is in the same directory.")
        return False
    
    print_success(f"SQL file found: {sql_path}")
    return True


def get_db_stats(db_path):
    """Retrieve statistics about the database tables."""
    if not db_path.exists():
        return None
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        stats = {
            'year_context': 0,
            'donators': 0,
            'customers': 0,
            'winning_numbers': 0,
            'items': 0,
            'blocks': 0,
            'draw_results': 0
        }
        
        # Check Year 2025
        cursor.execute("SELECT COUNT(*) FROM year_context WHERE current_year = 2025")
        stats['year_context'] = cursor.fetchone()[0]
        
        # Donators
        cursor.execute("SELECT COUNT(*) FROM donators")
        stats['donators'] = cursor.fetchone()[0]
        
        # Customers
        cursor.execute("SELECT COUNT(*) FROM customers")
        stats['customers'] = cursor.fetchone()[0]
        
        # Winning numbers for 2025
        cursor.execute("SELECT COUNT(*) FROM winning_numbers WHERE year = 2025")
        stats['winning_numbers'] = cursor.fetchone()[0]
        
        # Items for 2025
        cursor.execute("SELECT COUNT(*) FROM items WHERE year = 2025")
        stats['items'] = cursor.fetchone()[0]
        
        # Blocks
        cursor.execute("SELECT COUNT(*) FROM blocks")
        stats['blocks'] = cursor.fetchone()[0]
        
        # Draw Results for 2025
        cursor.execute("SELECT COUNT(*) FROM draw_result WHERE year = 2025")
        stats['draw_results'] = cursor.fetchone()[0]
        
        conn.close()
        return stats
        
    except sqlite3.Error as e:
        print_warning(f"Could not retrieve database statistics: {e}")
        return None


def print_stats(stats, title="Database Status"):
    """Print the database statistics to the console."""
    if not stats:
        print_warning("No statistics available")
        return
    
    print(f"\n{Colors.BOLD}{title}:{Colors.ENDC}")
    print(f"  Year 2025:         {stats['year_context']} {'✓' if stats['year_context'] > 0 else '✗'}")
    print(f"  Donators:          {stats['donators']}")
    print(f"  Customers:         {stats['customers']}")
    print(f"  Winning Numbers:   {stats['winning_numbers']}")
    print(f"  Items (Prizes):    {stats['items']}")
    print(f"  Blocks:            {stats['blocks']}")
    print(f"  Draw Results:      {stats['draw_results']}")
    print()


def validate_data(db_path):
    """Validate imported database records against expected defaults."""
    print_header("Validation")
    
    if not db_path.exists():
        print_error(f"Database not found: {db_path}")
        return False
    
    stats = get_db_stats(db_path)
    if not stats:
        return False
    
    print_stats(stats, "Current Data")
    
    # Validations
    success = True
    
    if stats['year_context'] == 0:
        print_error("Year 2025 is not initialized!")
        success = False
    else:
        print_success("Year 2025 exists")
    
    if stats['donators'] < 10:
        print_warning(f"Only {stats['donators']} donators found (expected: 10)")
    else:
        print_success(f"{stats['donators']} donators exist")
    
    if stats['customers'] < 30:
        print_warning(f"Only {stats['customers']} customers found (expected: 30)")
    else:
        print_success(f"{stats['customers']} customers exist")
    
    if stats['winning_numbers'] < 100:
        print_warning(f"Only {stats['winning_numbers']} winning numbers found (expected: 100)")
    else:
        print_success(f"{stats['winning_numbers']} winning numbers exist")
    
    if stats['items'] < 50:
        print_warning(f"Only {stats['items']} items found (expected: 50)")
    else:
        print_success(f"{stats['items']} items exist")
    
    if stats['blocks'] < 3:
        print_warning(f"Only {stats['blocks']} blocks found (expected: 3)")
    else:
        print_success(f"{stats['blocks']} blocks exist")
    
    return success


def clear_2025_data(db_path):
    """Clear database records for year 2025 in dependency order."""
    print_header("Deleting 2025 Data")
    
    if not db_path.exists():
        print_warning("Database does not exist - nothing to delete")
        return True
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # Enable Foreign Keys
        cursor.execute("PRAGMA foreign_keys = ON")
        
        print_info("Deleting draw results...")
        cursor.execute("DELETE FROM draw_assignments WHERE draw_result_id IN (SELECT id FROM draw_result WHERE year = 2025)")
        cursor.execute("DELETE FROM draw_result WHERE year = 2025")
        
        print_info("Deleting block assignments...")
        cursor.execute("DELETE FROM item_block_assignments WHERE item_id IN (SELECT id FROM items WHERE year = 2025)")
        
        print_info("Deleting winning numbers...")
        cursor.execute("DELETE FROM winning_numbers WHERE year = 2025")
        
        print_info("Deleting items...")
        cursor.execute("DELETE FROM items WHERE year = 2025")
        
        print_info("Deleting blocks...")
        cursor.execute("DELETE FROM blocks")
        
        print_info("Deleting Year Metadata...")
        cursor.execute("DELETE FROM year_metadata WHERE year = 2025")
        
        print_info("Deleting Year Context...")
        cursor.execute("DELETE FROM year_context WHERE current_year = 2025")
        
        conn.commit()
        conn.close()
        
        print_success("2025 data successfully deleted")
        return True
        
    except sqlite3.Error as e:
        print_error(f"Error during deletion: {e}")
        return False


def import_testdata(db_path, sql_path):
    """Execute SQL script imports into database."""
    print_header("Importing Test Data")
    
    print_info(f"Reading SQL file: {sql_path}")
    
    try:
        with open(sql_path, 'r', encoding='utf-8') as f:
            sql_script = f.read()
        
        print_success(f"SQL file loaded ({len(sql_script)} characters)")
        
        # Connect to DB
        print_info(f"Connecting to database: {db_path}")
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # Enable Foreign Keys
        cursor.execute("PRAGMA foreign_keys = ON")
        
        # Execute SQL
        print_info("Executing SQL script...")
        cursor.executescript(sql_script)
        
        conn.commit()
        conn.close()
        
        print_success("Test data successfully imported!")
        return True
        
    except FileNotFoundError:
        print_error(f"SQL file not found: {sql_path}")
        return False
    except sqlite3.Error as e:
        print_error(f"Database error: {e}")
        return False
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        return False


def main():
    """Main execution entry point."""
    parser = argparse.ArgumentParser(
        description='Imports test data for Adventskalender-Tombola 2025',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python load_testdata.py                    # Default import
  python load_testdata.py --validate         # Validation only
  python load_testdata.py --clear            # Delete 2025 data only
  python load_testdata.py --db custom.db     # Custom database file
  python load_testdata.py --force            # Skip confirmation prompts
        """
    )
    
    parser.add_argument(
        '--db',
        help='Path to database file (default: instance/database.db)',
        type=str
    )
    parser.add_argument(
        '--validate',
        help='Only validate, do not import',
        action='store_true'
    )
    parser.add_argument(
        '--clear',
        help='Only delete 2025 data, do not import',
        action='store_true'
    )
    parser.add_argument(
        '--force',
        help='Skip confirmation prompts before importing',
        action='store_true'
    )
    
    args = parser.parse_args()
    
    # Header
    print_header("Adventskalender-Tombola 2025 - Test Data Import")
    
    # Paths
    db_path = get_db_path(args.db)
    sql_path = get_sql_path()
    
    print_info(f"Database: {db_path}")
    print_info(f"SQL File: {sql_path}")
    
    # Check prerequisites
    if not check_prerequisites():
        return 1
    
    # Current status
    if db_path.exists():
        stats_before = get_db_stats(db_path)
        if stats_before:
            print_stats(stats_before, "Status BEFORE Import")
    else:
        print_warning("Database does not exist yet - will be created")
        stats_before = None
    
    # Validation only?
    if args.validate:
        success = validate_data(db_path)
        return 0 if success else 1
    
    # Deletion only?
    if args.clear:
        success = clear_2025_data(db_path)
        return 0 if success else 1
    
    # Prompt for confirmation (if existing data)
    if stats_before and not args.force:
        if stats_before.get('items', 0) > 0 or stats_before.get('year_context', 0) > 0:
            print_warning("Data for 2025 already exists!")
            print_warning("Existing data will be deleted and replaced with new test data.")
            
            response = input(f"\n{Colors.BOLD}Continue? [y/N]: {Colors.ENDC}").strip().lower()
            if response not in ['y', 'yes']:
                print_info("Cancelled.")
                return 0
    
    # Run import
    success = import_testdata(db_path, sql_path)
    
    if not success:
        return 1
    
    # Status after
    stats_after = get_db_stats(db_path)
    if stats_after:
        print_stats(stats_after, "Status AFTER Import")
    
    # Validation
    print()
    validate_data(db_path)
    
    # Success message
    print_header("Import completed!")
    print_success("Test data successfully imported.")
    print()
    print_info("Next steps:")
    print("  1. Start backend:      flask run")
    print("  2. Start draw:         POST /api/draws/2025")
    print("  3. View results:       GET /api/draws/2025/latest")
    print()
    
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print(f"\n{Colors.WARNING}Cancelled by user.{Colors.ENDC}")
        sys.exit(1)
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
