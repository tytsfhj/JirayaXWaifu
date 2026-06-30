import logging
import os
from supabase import create_client, Client
from bot.config import SUPABASE_URL, SUPABASE_KEY

logger = logging.getLogger(__name__)

_client: Client | None = None

def get_db() -> Client:
    global _client
    if _client is None:
        _client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _client

async def run_migrations():
    db = get_db()
    logger.info("Running database migrations...")

    migrations_dir = os.path.join(os.path.dirname(__file__), "..", "migrations")
    if not os.path.exists(migrations_dir):
        logger.warning("No migrations directory found")
        return

    try:
        db.rpc("create_migrations_table_if_not_exists", {}).execute()
    except Exception:
        try:
            db.table("schema_migrations").select("version").limit(1).execute()
        except Exception:
            pass

    migration_files = sorted([
        f for f in os.listdir(migrations_dir)
        if f.endswith(".sql")
    ])

    for filename in migration_files:
        version = filename.replace(".sql", "")
        try:
            existing = db.table("schema_migrations").select("version").eq("version", version).execute()
            if existing.data:
                continue

            filepath = os.path.join(migrations_dir, filename)
            with open(filepath, "r") as f:
                sql = f.read()

            db.rpc("exec_sql", {"sql": sql}).execute()
            db.table("schema_migrations").insert({"version": version}).execute()
            logger.info(f"Applied migration: {version}")
        except Exception as e:
            logger.error(f"Migration {version} failed: {e}")
