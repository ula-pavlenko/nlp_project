import os
import pandas as pd
import joblib # для сохранения модели в файл
from sklearn.pipeline import Pipeline, FeatureUnion
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
# from sklearn.model_selection import GroupShuffleSplit -- случайное разделение на train и test, выборки не пересекаются
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score, confusion_matrix, top_k_accuracy_score
import numpy as np

# Настройки
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FILE = os.path.join(BASE_DIR, "data", "dataset.parquet")
MODELS_DIR = os.path.join(BASE_DIR, "models")
MODEL_FILE = os.path.join(MODELS_DIR, "pipeline.joblib")

def main():
    print("Загружаем датасет...")
    df = pd.read_parquet(DATA_FILE)

    # Убираем возможные пустые строки
    df = df[df['text'].str.strip().astype(bool)] # при приведении строки к boolean оставляем только непустые (True) строки

    # X = df['text']
    # y = df['author']
    # groups = df['source'] # группируем по книгам

    print('Разделяем данные на train и test (по каждому автору)...')

    # Прошлое решение с GroupShuffleSplit

    # GroupShuffleSplit гарантирует, что чанки из одной книги не попадут одновременно в train и test
    # gss = GroupShuffleSplit(n_splits = 1, test_size = 0.2, random_state = 42) # 1 разделение на train, test. Test = 20% данных
    # train_idx, test_idx = next(gss.split(X, y, groups=groups)) # next -- берем первый и единственный результат

    # X_train, X_test = X.iloc[train_idx], X.iloc[test_idx] # из df текстов и авторов берутся соответствующие 
    # y_train, y_test = y.iloc[train_idx], y.iloc[test_idx] # строки по индексам

    # print(f'В train {len(X_train)} чанков, в test {len(X_test)} чанков')

    train_dfs = []
    test_dfs = []

    # Проходим по каждому автору отдельно
    for author in df['author'].unique():
        author_df = df[df['author'] == author]
        unique_books = author_df['source'].unique().tolist()

        if len(unique_books) < 2:
            print(f'У автора {author} всего одна книга, она пойдет в train')
            train_dfs.append(author_df)
            continue

        # Откладываем 20% книг в test (как минимум 1 книгу автора)
        n_test_books = max(1, int(len(unique_books) * 0.2))

        train_books, test_books = train_test_split(
            unique_books,
            test_size = n_test_books,
            random_state = 42
        )

        train_dfs.append(author_df[author_df['source'].isin(train_books)])
        test_dfs.append(author_df[author_df['source'].isin(test_books)])

    # Склеиваем все обратно
    train_df = pd.concat(train_dfs, ignore_index=True) # отдельные датафреймы по авторам собираются в одну обучающую выборку с новыми сковзными индексами (от 0 до конца)
    test_df = pd.concat(test_dfs, ignore_index=True)

    X_train = train_df['text']
    y_train = train_df['author']
    X_test = test_df['text']
    y_test = test_df['author']

    print(f'В train {len(X_train)} чанков, в test {len(X_test)} чанков')
    print(f'Распределение в тесте:\n{y_test.value_counts()}')

    print("Создаем пайплайн (TF-IDF + LogisticRegression)...")
    # Объединяем признаки -- слова (1-2 граммы) и символы (2-4 граммы). Это поможет уловить и лексику, и стиль (пунктуация, окончания)
    vectorizer = FeatureUnion([
        ('word_tfidf', TfidfVectorizer(ngram_range=(1, 2), max_features=20000, sublinear_tf=True)), # сглаживание частот
        ('char_tfidf', TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4), max_features=20000, sublinear_tf=True)) # char_wb -- символ в пределах word boundaries
    ])

    pipeline = Pipeline([
        ('features', vectorizer),
        ('clf', LogisticRegression(solver='lbfgs', C=1.0, class_weight='balanced', max_iter=1000))
    ]) # многоклассовая классификация, алгоритм оптимизации lbfgs для разреженных данных, балансировка классов

    print('Обучение модели...')
    pipeline.fit(X_train, y_train)

    print('Оценка на тестовой выборке...')
    y_pred = pipeline.predict(X_test) # ограниченное предсказание, жесткое решение
    y_proba = pipeline.predict_proba(X_test) # матрица probabilities по авторам
    classes = pipeline.classes_ # соответствие столбца матрицы вероятностей автору

    # Метрики
    acc = accuracy_score(y_test, y_pred)
    macro_f1 = classification_report(y_test, y_pred, output_dict=True)['macro avg']['f1-score'] # report в виде словаря, чтобы достать по ключу значение

    # Топ-3 accuracy
    # Нужно преобразовать y_test в индексы классов для метрики top_k_accuracy_score
    y_test_indices = [np.where(classes==label)[0][0] for label in y_test]
    top3_acc = top_k_accuracy_score(y_test_indices, y_proba, k=3, labels=list(range(len(classes))))

    print('Результаты:')
    print(f'Accuracy: {acc:.4f}')
    print(f'Macro-F1: {macro_f1:.4f}') # среднее арифметическое f1-мер по авторам
    print(f'Top-3 Accuracy: {top3_acc:.4f}')

    print(f'Матрица ошибок:\n{confusion_matrix(y_test, y_pred, labels=classes)}')
    print(f'Классы (авторы): {classes}')

    print(f'Детальный отчет по классам:\n{classification_report(y_test, y_pred)}')

    # Сохраняем модель
    os.makedirs(MODELS_DIR,  exist_ok=True)
    joblib.dump(pipeline, MODEL_FILE)
    print(f'Модель сохранена в файл {MODEL_FILE}')

if __name__ == '__main__':
    main()
