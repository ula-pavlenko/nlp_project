let myChart = null; // Глобальная переменная для графика

async function analyzeText() {
    const text = document.getElementById('inputText').value;
    const button = document.getElementById('analyzeButton');
    const errorBox = document.getElementById('errorBox');
    const resultBox = document.getElementById('resultBox');

    errorBox.innerText=''; // очистить текст внутри блока с ошибками
    resultBox.classList.remove('show'); // .show отображает результаты в css

    if (!text || text.trim().length === 0) { // если нет текста ИЛИ длина обрезанного по краям текста (аналог strip()) -- 0, то ошибка
        errorBox.innerText = 'Пожалуйста, введите текст.';
        return;
    }

    button.disabled = true; // кнопка неактивна в процессе анализа
    button.innerText = 'Фрагмент анализируется...';

    try {
        // Создаем искусственную задержку ответа модели, чтобы увидеть изменения кнопки (неактивность с серой подсветкой)
        await new Promise(resolve => setTimeout(resolve, 2000)); // ждем 2 секунды
        // Отправляем get-запрос на сервер в main.py, превращая текст в корректную URL-запись (обработка специальных символов)
        const response = await fetch(`/api/analyze?text=${encodeURIComponent(text)}`);

        if (!response.ok) {
            const err = await response.json(); 
            throw new Error(err.detail ? err.detail.message : 'Ошибка сервера') // Тернарный оператор: выводится сообщение по ошибке из API или текст 'Ошибка сервера'
        }

        const data = await response.json(); // Ответ сервера в формате .json парсится в JS-объект
        displayResults(data);
    }

    catch (error) {
        errorBox.innerText = 'Ошибка: ' + error.message;
    }

    finally {
        button.disabled = false; // кнопка вновь активна
        button.innerText = 'Анализировать';
    }
}

function displayResults(data) {
    document.getElementById('resultBox').classList.add('show'); // добавляем отображение результатов в css

    // Вердикт
    document.getElementById('verdictAuthor').innerText = `Наиболее вероятный автор: ${data.suspected_author.toUpperCase()}`;
    document.getElementById('verdictScore').innerText = `Уверенность модели: ${(data.score * 100).toFixed(2)}%`; // округляем проценты до 2-х знаков после запятой, тип данных - строка, а не число

    // График Bar Chart
    const ctx = document.getElementById('scoreChart').getContext('2d'); // график в двумерном пространстве (на плоскости)

    // Собираем всех авторов (первый и остальные по убыванию)
    const labels = [data.suspected_author, ...data.top_scores.map(s => s.author)]; // ... spread-развертывание массива, через map() возвращаем авторов по ключу для каждого элемента
    const scores = [data.score, ...data.top_scores.map(s => s.score)]; // по ключу достаем скоры остальных авторов за счет map()

    if (myChart) myChart.destroy(); // удаляем старый график, если был

    myChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Вероятность',
                data: scores,
                backgroundColor: 'rgba(54, 162, 235, 0.6)',
                borderColor: 'rgba(54, 162, 235, 1)',
                borderWidth: 1
            }]
        },
        options: {
            scales: {y: {beginAtZero: true, max: 1.0}}, // скоры имеют диапазон [0,1]
            plugins: {legend: {display: false}}
        }
    });

    // Таблица стилистических признаков
    const tbody = document.querySelector('#featuresTable tbody'); // поиск по селектору
    tbody.innerHTML = ''; // очищаем таблицу

    for (const [key, val] of Object.entries(data.style_features)) {
        const row = `<tr>
        <td>${key}</td>
        <td>${val.text_value}</td>
        <td>${val.author_avg}</td>
        <td style="color: ${val.style_difference > 0 ? 'green' : 'red'}">
        ${val.style_difference > 0 ? '+' : ''}${val.style_difference}</td> 
        </tr>`; // при положительной разнице реальных метрик и эталонных возвращаем зеленую подсветку и +
        tbody.innerHTML += row; // заполняем таблицу построчно
    }
}