# Лабораторная работа № 3. Вариант 10

Сервер на Python и FastAPI вычисляет суммы главной и побочной диагоналей квадратной матрицы.

## Запуск в VS Code

Откройте папку проекта и выполните в терминале VS Code (macOS):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

В Windows Git Bash используйте `py -m venv .venv` и `source .venv/Scripts/activate` для первых двух шагов.

## Проверка API

Откройте [Swagger UI](http://127.0.0.1:8000/docs), выберите `POST /matrix/diagonal-sums`, нажмите **Try it out**, вставьте JSON и нажмите **Execute**.

```json
{"matrix": [[1,2,3],[4,5,6],[7,8,9]]}
```

Ответ HTTP 200:

```json
{"main_diagonal_sum":15,"secondary_diagonal_sum":15,"total_sum":25}
```

Поле `matrix` содержит строки непустой квадратной матрицы. Допустимы целые и конечные дробные числа, в том числе отрицательные. Сумма каждой диагонали включает все её элементы. Общая сумма включает центральную ячейку один раз, если порядок матрицы нечётный. Например, для `{"matrix":[[7]]}` все три суммы равны 7.

HTTP 422 возвращается при отсутствии поля `matrix`, пустой или неквадратной матрице, строках, логических значениях, `null` вместо чисел, некорректном JSON и переполнении при вычислении суммы.

## Окружение

На macOS вместо Git Bash из комплекта Git for Windows используются Git и системный Bash. PostgreSQL установлен и проверяется командой `psql -d postgres -c "SELECT 1;"`. Для вычисления диагоналей серверу достаточно тела HTTP-запроса.
