import math

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, FiniteFloat, StrictInt, field_validator

app = FastAPI(title="Лабораторная № 3 — Диагонали матрицы")


class MatrixRequest(BaseModel):
    matrix: list[list[StrictInt | FiniteFloat]]

    @field_validator("matrix", mode="before")
    @classmethod
    def validate_matrix(cls, matrix: object) -> list:
        if not isinstance(matrix, list) or not matrix:
            raise ValueError("Матрица должна быть непустым массивом строк.")

        size = len(matrix)
        for row in matrix:
            if not isinstance(row, list) or len(row) != size:
                raise ValueError("Матрица должна быть квадратной.")
            if any(type(value) not in (int, float) for value in row):
                raise ValueError("Элементы матрицы должны быть числами.")
        return matrix


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc: RequestValidationError):
    detail = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


class DiagonalSums(BaseModel):
    main_diagonal_sum: int | float
    secondary_diagonal_sum: int | float
    total_sum: int | float


@app.post("/matrix/diagonal-sums", response_model=DiagonalSums)
def diagonal_sums(body: MatrixRequest) -> DiagonalSums:
    matrix = body.matrix
    size = len(matrix)
    try:
        main = sum(matrix[i][i] for i in range(size))
        secondary = sum(matrix[i][size - 1 - i] for i in range(size))
        total = main + sum(
            matrix[i][size - 1 - i] for i in range(size) if 2 * i != size - 1
        )
        sums = (main, secondary, total)
        if any(
            isinstance(value, float) and not math.isfinite(value) for value in sums
        ):
            raise OverflowError
    except OverflowError:
        raise HTTPException(422, "Сумма выходит за диапазон чисел.") from None

    return DiagonalSums(
        main_diagonal_sum=main,
        secondary_diagonal_sum=secondary,
        total_sum=total,
    )
