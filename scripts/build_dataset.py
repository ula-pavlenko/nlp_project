import pandas as pd
from pymongo import MongoClient
import os

# Настройки
MONGO_URI = 'mongodb://localhost:27017'
DB_NAME = 'stylometry'
AUTHORS = ['lewis', 'martin', 'pratchett', 'rowling', 'tolkien']

# Путь к папке data
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
OUTPUT_FILE = os.path.join(DATA_DIR, 'dataset.parquet')

def main():
    print('Подключаемся к MongoDB Compass...')
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]

    all_chunks = []

    for author in AUTHORS:
        print(f'Обрабатываем автора {author}...')
        collection = db[author]

        # Ищем документ этого автора
        doc = collection.find_one({"author": author})

        if not doc:
            print(f'Автор {author} не найден в базе данных.')
            continue

        # Проходим по всем книгам автора
        for work in doc.get('works', []):
            source = work.get('source', 'unknown')

            # Проходим по всем чанкам в книге
            for chunk in work.get('chunks', []):
                text = chunk.get('text', '')
                word_count = chunk.get('word_count', 0)

                # Пропускаем пустые чанки
                if len(text.strip()) > 0:
                    all_chunks.append({
                        "author": author,
                        "source": source,
                        "text": text,
                        "word_count": word_count
                    })
    client.close()

    # Превращаем список словарей в таблицу pandas - DataFrame
    df = pd.DataFrame(all_chunks)

    print(f'Итоги сбора данных:\nВсего чанков собрано: {len(df)}\nРаспределение по авторам:\n{df['author'].value_counts()}')

    # Сохраняем в файл parquet (быстрый и компактный формат)
    os.makedirs(DATA_DIR, exist_ok=True)
    df.to_parquet(OUTPUT_FILE, index=False)
    print(f'Датасет сохранен в {OUTPUT_FILE}')

if __name__ == '__main__':
    main()