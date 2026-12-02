from contextlib import asynccontextmanager
import random
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles # подключаем папку static с html-кодом страницы, стилями и js-скриптом
from pydantic import BaseModel, Field
import regex
# Импортируем движок из predictor.py
from app.predictor import load_resources, analyze_text

# Схемы (Pydantic)
class Score(BaseModel):
    author: str = Field(..., examples=["tolkien"], description="Имя автора")
    score: float = Field(..., ge=0, le=1, description="Вероятность принадлежности текста автору")

class StyleFeature(BaseModel):
    text_value: float = Field(..., description='Значение стилистического признака во входном тексте')
    author_avg: float = Field(..., description='Среднее значение признака у предсказанного автора (из эталона)')
    style_difference: float = Field(..., description='Разница стиля между текстом и эталоном')

class AnalyzeResponse(BaseModel):
    suspected_author: str = Field(..., examples=["rowling"], description="Наиболее вероятный автор")
    score: float = Field(..., ge=0, le=1, description="Уверенность модели")
    # style_features -- это словарь с деталями по каждому стилистическому признаку
    style_features: dict[str, StyleFeature] = Field(..., description="Стилистические характеристики текста")
    top_scores: list[Score] = Field(..., description="Остальные кандидаты по убыванию")

# Lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Загружаем модель и стили при старте сервера
    load_resources()
    yield
    
app = FastAPI(lifespan=lifespan, title="Stylometry API", description="""API для стилометрического анализа: определение автора 
фрагмента текста среди фэнтези-писателей.""")

# Подключаем папку static, чтобы сервер мог отдавать файлы из нее
app.mount('/static', StaticFiles(directory='./app/static'), name='static')

@app.get('/')
def read_root():
    '''Отдает главную страницу сайта (index.html)'''
    return FileResponse('./app/static/index.html')

@app.get('/api/health', tags=["service"], summary="Проверка доступности сервиса")
def health():
        return 'ok'

def is_latin(text: str) -> bool:
    if len(regex.findall(r'(?![a-zA-Z])\p{L}', text)) > 0:
        return False
    else:
        return True

@app.get('/api/analyze', response_model=AnalyzeResponse, tags=["analysis"], summary="Определение автора фрагмента")
def define_author(text: str = Query(...,
                                    description='Текст для анализа на английском языке',
                                    json_schema_extra={
                                        "minLength": 1,
                                        "maxLength": 2500
                                    }
                                    )) -> AnalyzeResponse: #= Query(..., min_length=1, max_length=2500)) 
    # Валидация данных
    if len(text) == 0: 
        raise HTTPException(status_code=400, detail= {'error': 'empty_text', 
                                                      'message': 'Текст не должен быть пустым'})                                            
    if len(text) > 2500:
        raise HTTPException(status_code=400, detail= {'error': 'text_too_long',
                                                      'message': 'Текст длиннее 2500 символов',
                                                      'limit': 2500})
    if not is_latin(text):
        raise HTTPException(status_code=400, detail= {'error': 'unsupported_language',
                                                      'message': 'Поддерживается только латиница'})
    
    # Вызов движка из app/predictor.py
    try:
        result = analyze_text(text)
    except Exception as e:
        raise HTTPException(status_code=500, detail={
                                                    'error': 'analysis_failed',
                                                    'message': f'Ошибка при анализе текста: {str(e)}'})
    # Возвращаем результат (Pydantic автоматически проверит типы)
    return result


    # # Бывшая заглушка функции analyze_text на основе random
    # authors = ["lewis", "martin", "pratchett", "rowling", "tolkien"]
    # all_scores = sorted(
    #     [{'author': random.choice(authors), 'score': round(random.random(), 2)} for a in range(4)],
    #     key=lambda x: x.get('score'),
    #     reverse=True
    # )
    # style_features = 'стилистические характеристики автора'
    # return {
    #     'suspected_author': all_scores[0]['author'],
    #     'score': all_scores[0]['score'],
    #     'style_features': style_features,
    #     'top_scores': all_scores[1:]
    # }