from database_config import Database
from sqlalchemy import text

db = Database()
session = db.Session()

print("\n--- FULL CONTENT OF 'person_type' TABLE ---")

try:
    # We select specific columns to be sure of the order
    result = session.execute(text("SELECT id, person_type_name, image_path, embedding FROM person_type"))
    rows = result.fetchall()

    if not rows:
        print("❌ Table is empty.")
    else:
        print(f"✅ Found {len(rows)} rows:\n")
        for row in rows:
            p_id = row[0]
            name = row[1]
            path = row[2]
            
            # This is the embedding column (index 3)
            # It might look like "[]" (empty) or "[0.123, ...]" (full)
            emb = row[3] 
            
            # Truncate long embeddings for display so they don't fill the screen
            if emb and len(str(emb)) > 50:
                display_emb = str(emb)[:50] + "... (truncated)"
            else:
                display_emb = str(emb)

            print(f"ID: {p_id} | Name: {name}")
            print(f"   Image: {path}")
            print(f"   Embed: {display_emb}")
            print("-" * 30)

except Exception as e:
    print(f"Error: {e}")
finally:
    session.close() 