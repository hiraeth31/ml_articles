import sqlite3
import os

# Имя файла базы данных
DB_NAME = "ml_articles.db"


def create_database():
    # Подключаемся к БД (если файла нет, он будет создан)
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # SQL-запрос для создания таблицы
    create_table_query = """
    CREATE TABLE IF NOT EXISTS articles (
        guid TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        description TEXT,
        url TEXT UNIQUE,
        published_at TEXT,
        comments_count INTEGER DEFAULT 0,
        created_at_utc TEXT NOT NULL,
        rating INTEGER DEFAULT 0
    );
    """

    try:
        cursor.execute(create_table_query)
        conn.commit()
        print(f"База данных '{DB_NAME}' и таблица 'articles' успешно созданы (или уже существовали).")
    except sqlite3.Error as e:
        print(f"Ошибка при создании базы данных: {e}")
    finally:
        conn.close()


if __name__ == "__main__":
    create_database()