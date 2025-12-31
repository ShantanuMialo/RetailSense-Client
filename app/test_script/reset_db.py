from database_config import Database, Base, engine
from sqlalchemy import text

# 1. Connect to the database
db = Database()
session = db.Session()

print("⚠️  WARNING: Deleting 'person_type' table...")

try:
    # 2. Execute the Drop Table command
    session.execute(text("DROP TABLE IF EXISTS person_type CASCADE;"))
    session.commit()
    print("✅ Table 'person_type' deleted successfully.")

    # 3. Recreate the table immediately using your updated Python code
    print("🔄 Recreating table with new columns...")
    Base.metadata.create_all(bind=engine)
    print("✅ New table created! It now has the 'image_path' column.")

except Exception as e:
    session.rollback()
    print(f"❌ Error: {e}")
finally:
    session.close()