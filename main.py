import requests
from bs4 import BeautifulSoup
import time
import datetime
import random
import uuid
import sqlite3
from datetime import timezone

DB_NAME = "articles.db"
TARGET_COUNT = 5000
BASE_URL = "https://www.newsvl.ru"

# Заголовки, чтобы сайт принимал нас за браузер
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
}

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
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
    """)
    conn.commit()
    conn.close()

def save_article_to_db(article_data):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    item_guid = str(uuid.uuid4())
    created_at = datetime.datetime.now(timezone.utc).isoformat()

    data_tuple = (
        item_guid,
        article_data.get('title'),
        article_data.get('description'),
        article_data.get('url'),
        article_data.get('published_at'),
        article_data.get('comments_count', 0),
        created_at,
        article_data.get('rating', 0)
    )

    query = """
    INSERT INTO articles (
        guid, title, description, url, published_at, comments_count, created_at_utc, rating
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """

    try:
        cursor.execute(query, data_tuple)
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    except Exception as e:
        print(f"[Ошибка БД] {e}")
        return False
    finally:
        conn.close()


def get_soup(url):
    try:
        time.sleep(random.uniform(0.3, 0.6))

        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        response.encoding = response.apparent_encoding

        return BeautifulSoup(response.text, 'html.parser')
    except Exception as e:
        print(f"[Ошибка сети] {url}: {e}")
        return None


def parse_article_content(url):
    soup = get_soup(url)
    if not soup:
        return None

    # 1. Заголовок
    title_tag = soup.find('h1', class_='story__title')
    title = title_tag.get_text(strip=True) if title_tag else "Без заголовка"

    # 2. Текст статьи
    content_div = soup.find('div', class_='story__text')
    description = ""

    if content_div:
        # Убираем скрипты
        for script in content_div(["script", "style", "iframe"]):
            script.decompose()
        # Получаем чистый текст
        description = content_div.get_text(separator="\n", strip=True)

    # 3. Дата публикации (из мета-тега)
    published_at = None
    meta_date = soup.find('meta', itemprop='dateCreated')
    if meta_date:
        published_at = meta_date.get('content')
    else:
        # Запасной вариант
        meta_date_alt = soup.find('meta', property='article:published_time')
        if meta_date_alt:
            published_at = meta_date_alt.get('content')

    return {
        'title': title,
        'description': description,
        'url': url,
        'published_at': published_at,
        'comments_count': 0,
        'rating': 0
    }

def main():
    init_db()

    saved_count = 0
    page_number = 1  #с первой страницы ленты

    while saved_count < TARGET_COUNT:
        # Формируем URL страницы ленты: https://www.newsvl.ru/?page=1
        if page_number == 1:
            list_url = BASE_URL
        else:
            list_url = f"{BASE_URL}/?page={page_number}"

        print(f"\n---> Скан страницы №{page_number} | {list_url}")

        soup = get_soup(list_url)

        if not soup:
            print("Не удалось загрузить ленту. 5 сек и повтор")
            time.sleep(5)
            continue

        # Собираем ссылки на новости со страницы
        headers = soup.find_all("h3", class_="story-list__item-title")

        daily_links = []
        for h3 in headers:
            a_tag = h3.find('a')
            if a_tag and a_tag.get('href'):
                href = a_tag.get('href')
                if href.startswith('/'):
                    full_url = BASE_URL + href
                else:
                    full_url = href

                # Исключаем ссылки на фоторепортажи, если нужно (там обычно мало текста)
                # if '/photos/' not in full_url:
                daily_links.append(full_url)

        print(f"Найдено ссылок: {len(daily_links)}")

        if not daily_links:
            print("Ссылки закончились")
            break

        # Пробегаемся по ссылкам
        for url in daily_links:
            if saved_count >= TARGET_COUNT:
                break

            # Проверка дублей в БД
            conn = sqlite3.connect(DB_NAME)
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM articles WHERE url = ?", (url,))
            exists = cur.fetchone()
            conn.close()

            if exists:
                print(f"[SKIP] Уже есть: {url}")
                continue

            print(f"[{saved_count + 1}/{TARGET_COUNT}] {url}  ", end="")

            try:
                article = parse_article_content(url)

                # статью меньше 50 символом откидываем
                if article and article['description'] and len(article['description']) > 50:
                    if save_article_to_db(article):
                        print("OK")
                        saved_count += 1
                    else:
                        print("ERR (DB)")
                else:
                    print("мало текста")
            except Exception as e:
                print(f"ошибка {e}")

        # переход к следующей странице
        page_number += 1

    print("\n ура победа победа победа")
    print(f"Всего сохранено: {saved_count}")


if __name__ == "__main__":
    main()