"""
One-time database schema setup for Jiraya X Waifu Bot.

USAGE (choose one):
  1. Run this script with DATABASE_URL set:
       DATABASE_URL="postgresql://postgres:<password>@db.<ref>.supabase.co:5432/postgres" python apply_schema.py
  
  2. Apply schema manually:
       - Go to https://supabase.com/dashboard/project/_/sql
       - Paste contents of migrations/001_initial_schema.sql
       - Click Run
       - Then run: python seed.py

This script tries multiple methods to apply the schema.
"""
import os, sys, re
from dotenv import load_dotenv
load_dotenv()

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")

ref_match = re.search(r"https://([a-z0-9]+)\.supabase\.co", SUPABASE_URL)
PROJECT_REF = ref_match.group(1) if ref_match else ""

with open("migrations/001_initial_schema.sql") as f:
    SCHEMA_SQL = f.read()


def try_psycopg2(dsn: str) -> bool:
    try:
        import psycopg2
        conn = psycopg2.connect(dsn, connect_timeout=15, sslmode="require")
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(SCHEMA_SQL)
        conn.close()
        print("✅ Schema applied via psycopg2!")
        return True
    except ImportError:
        print("psycopg2 not installed.")
    except Exception as e:
        print(f"psycopg2 failed: {e}")
    return False


def try_supabase_bootstrap() -> bool:
    """Try to bootstrap exec_sql by calling it statement by statement
    using the PostgREST RPC gateway in a creative way."""
    try:
        from supabase import create_client
        db = create_client(SUPABASE_URL, SUPABASE_KEY)
        
        # First try the built-in pg_catalog to create our bootstrap function
        # This works if service_role has the right permissions
        bootstrap_sql = """
CREATE OR REPLACE FUNCTION public.exec_sql(sql TEXT)
RETURNS VOID AS $$
BEGIN
    EXECUTE sql;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
"""
        # Split schema into individual statements and try via transaction
        # Unfortunately without exec_sql we can't run DDL via PostgREST
        # unless Supabase has extensions enabled
        
        # Try using Supabase's built-in functions
        # pg_catalog.pg_get_functiondef etc. are readable but not writable
        
        print("Cannot bootstrap exec_sql without direct DB access.")
        return False
    except Exception as e:
        print(f"Bootstrap failed: {e}")
    return False


def print_manual_instructions():
    print("""
╔══════════════════════════════════════════════════════════════════╗
║           MANUAL SCHEMA SETUP REQUIRED                          ║
╠══════════════════════════════════════════════════════════════════╣
║                                                                  ║
║  1. Open Supabase SQL Editor:                                   ║
║     https://supabase.com/dashboard/project/%s/sql/new          ║
║                                                                  ║
║  2. Copy and paste the entire contents of:                      ║
║     migrations/001_initial_schema.sql                           ║
║                                                                  ║
║  3. Click "Run" (or press Cmd/Ctrl + Enter)                     ║
║                                                                  ║
║  4. After the schema is applied, run:                           ║
║     python seed.py                                              ║
║                                                                  ║
║  5. Then restart the bot workflow.                              ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
""" % PROJECT_REF)


if __name__ == "__main__":
    print("=" * 60)
    print("  Jiraya X Waifu — Schema Setup")
    print("=" * 60)
    
    applied = False
    
    # Method 1: Use DATABASE_URL if provided
    if DATABASE_URL:
        print(f"\nMethod 1: psycopg2 with DATABASE_URL...")
        applied = try_psycopg2(DATABASE_URL)
    
    # Method 2: Construct DSN from Supabase URL + service_role (some configs)
    if not applied and PROJECT_REF:
        for user in [f"postgres.{PROJECT_REF}", "postgres"]:
            dsn = f"postgresql://{user}:{SUPABASE_KEY}@db.{PROJECT_REF}.supabase.co:5432/postgres"
            print(f"\nMethod 2: psycopg2 with {user}@db.supabase.co...")
            if try_psycopg2(dsn):
                applied = True
                break
            
            dsn_pooler = f"postgresql://{user}:{SUPABASE_KEY}@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
            print(f"\nMethod 3: psycopg2 with pooler...")
            if try_psycopg2(dsn_pooler):
                applied = True
                break
    
    if applied:
        print("\nRunning seed script...")
        import seed
        seed.seed_owner()
        seed.seed_characters()
        seed.seed_shop()
        print("\n✅ Complete! Run: python run.py")
    else:
        print_manual_instructions()
        sys.exit(1)
