# db.py
import aiosqlite

DB_PATH = "shop.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        # Товары
        await db.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                price INTEGER NOT NULL,
                photo_id TEXT DEFAULT ''
            )
        ''')
        # Настройки (О нас, контакты)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        # Стандартные настройки, если их нет
        await db.execute('''
            INSERT OR IGNORE INTO settings (key, value) VALUES
            ('about', 'Мы продаём лучшие игровые и рабочие сборки ПК.'),
            ('contacts', 'Связь: @manager_username')
        ''')
        await db.commit()

# ----- Товары -----
async def get_categories():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT DISTINCT category FROM products")
        rows = await cursor.fetchall()
        return [row[0] for row in rows]

async def get_products_by_category(category: str):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT id, name, description, price, photo_id FROM products WHERE category=?",
            (category,)
        )
        return await cursor.fetchall()

async def get_product(product_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT id, category, name, description, price, photo_id FROM products WHERE id=?",
            (product_id,)
        )
        return await cursor.fetchone()

async def add_product(category, name, description, price, photo_id=""):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO products (category, name, description, price, photo_id) VALUES (?,?,?,?,?)",
            (category, name, description, price, photo_id)
        )
        await db.commit()

async def update_product(product_id, category, name, description, price, photo_id=None):
    async with aiosqlite.connect(DB_PATH) as db:
        if photo_id:
            await db.execute(
                "UPDATE products SET category=?, name=?, description=?, price=?, photo_id=? WHERE id=?",
                (category, name, description, price, photo_id, product_id)
            )
        else:
            await db.execute(
                "UPDATE products SET category=?, name=?, description=?, price=? WHERE id=?",
                (category, name, description, price, product_id)
            )
        await db.commit()

async def delete_product(product_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM products WHERE id=?", (product_id,))
        await db.commit()

# ----- Настройки -----
async def get_setting(key: str) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = await cursor.fetchone()
        return row[0] if row else ""

async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)",
            (key, value)
        )
        await db.commit()