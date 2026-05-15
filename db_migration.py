import sqlite3

def run():
    conn = sqlite3.connect("db.sqlite3")
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN language VARCHAR(10) DEFAULT 'uz'")
        conn.commit()
        print("Column 'language' added successfully.")
    except sqlite3.OperationalError as e:
        print(f"Migration error (might already exist): {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    run()
