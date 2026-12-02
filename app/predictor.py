import joblib
import os
import json
import regex
import numpy as np
from pathlib import Path
from sklearn.pipeline import Pipeline 

# Настройки путей
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / 'models' / 'pipeline.joblib'
STYLES_PATH = BASE_DIR / 'data' / 'styles.json'

# Глобальная переменная для хранения модели (чтобы загружать ее один раз при старте)
_pipeline: Pipeline | None=None
_styles: dict| None=None

def load_resources():
    '''Загружает модель и стили в память. Вызывается один раз при старте сервера.'''
    global _pipeline, _styles
    print('Загружаем модель...')
    _pipeline = joblib.load(MODEL_PATH)

    print('Загружаем эталонные стили...')
    with open(STYLES_PATH, 'r', encoding='UTF-8') as f:
        _styles = json.load(f)
    print('Ресурсы загружены.')

def calculate_text_features(text: str) -> dict:
    '''Считает стилометрические признаки для входного текста (согласно styles.json)'''
    # Разбиваем текст на слова (в регвыражении буквы и апострофы)
    words = regex.findall(r'\b[\w\']+\b', text)
    if not words: return {}

    word_lengths = [len(w) for w in words]

    # Разбиваем на предложения (по типичным знакам препинания .!?)
    sentences = regex.split(r'(?<=[.?!])\s+', text.strip())
    sentences = [s for s in sentences if s] # удаляем пустые предложения
    sentence_lengths = [len(regex.findall(r'\b[\w\']+\b', s)) for s in sentences]

    # Считаем базовые метрики
    features = {
        "avg_word_length": round(np.mean(word_lengths), 3) if word_lengths else 0,
        "avg_sentence_length": round(np.mean(sentence_lengths), 3) if sentence_lengths else 0,
        "std_sentence_length": round(np.std(sentence_lengths), 3) if len(sentence_lengths) > 1 else 0,
        "type_token_ratio": round(len(set(w.lower() for w in words)) / len(words), 3), # коэффициент лексического разнообразия
        # Доля знаков препинания от общего числа символов
        "punctuation_density": round(len(regex.findall(r'[.,?!:;]', text)) / len(text), 3) if text else 0,
        "comma_per_sentence": round(text.count(',') / len(sentences), 3) if sentences else 0
    }
    return features

def analyze_text(text: str) -> dict:
    """Главная функция: принимает текст для стилометрического анализа, возвращает словарь с результатами"""
    if _pipeline is None or _styles is None:
        raise RuntimeError('Модель не загружена, вызовите load_resources()')
    
    # 1. Получаем вероятности от модели
    proba = _pipeline.predict_proba([text])[0] # predict_proba работает с типом list
    classes = _pipeline.classes_

    # 2. Сортируем авторов по убыванию вероятности, создаем список пар (автор, вероятность)
    sorted_indices = np.argsort(proba)[::-1] # argsort сортирует в порядке возрастания, возвращая индексы. Разворачиваем массив и сортируем от большего к меньшему

    suspected_author = classes[sorted_indices[0]]
    score = float(proba[sorted_indices[0]])

    # Формируем top_scores для остальных (кроме первого)
    top_scores = []
    for idx in sorted_indices[1:]:
        top_scores.append({
            "author": classes[idx],
            "score": round(float(proba[idx]), 4)
        })

    # 3. Считаем стилевые признаки текста и сравниваем с эталоном
    text_features = calculate_text_features(text)
    author_style = _styles.get(suspected_author, {}).get('style', {})

    # Находим отклонения от эталона (показываем отличия текста)
    style_comparison = {}
    for key, val in text_features.items():
        if key in author_style:
            # Считаем разницу реальных стилей и эталонных
            diff = round((val - author_style[key]), 3)
            style_comparison[key] = {
                "text_value": val,
                "author_avg": author_style[key],
                "style_difference": diff
            }

    return {
        'suspected_author': suspected_author,
        'score': round(score, 4),
        'top_scores': top_scores,
        'style_features': style_comparison
    }
