from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from werkzeug.security import check_password_hash, generate_password_hash
from itsdangerous import URLSafeTimedSerializer

from backend.core.config import get_settings


router = APIRouter(prefix="/api/auth", tags=["authentication"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=128)


class OperatorCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="operator", pattern="^(operator|admin)$")


@router.post("/operators")
async def create_operator(request: Request, operator: OperatorCreate):
    connection = request.app.state.database.connection
    try:
        connection.execute(
            "INSERT INTO operators (username, password_hash, role) VALUES (?, ?, ?)",
            (operator.username, generate_password_hash(operator.password), operator.role),
        )
        connection.commit()
    except Exception as error:
        raise HTTPException(status_code=409, detail="Operator already exists") from error
    return {"username": operator.username, "role": operator.role}


@router.post("/login")
async def login(request: Request, credentials: LoginRequest):
    row = request.app.state.database.connection.execute(
        "SELECT password_hash, role, enabled FROM operators WHERE username = ?",
        (credentials.username,),
    ).fetchone()
    if row is None or not row[2] or not check_password_hash(row[0], credentials.password):
        raise HTTPException(status_code=401, detail="Invalid operator credentials")
    secret = get_settings().api_secret_key
    token = URLSafeTimedSerializer(secret).dumps({
        "username": credentials.username,
        "role": row[1],
    })
    return {"access_token": token, "token_type": "bearer", "role": row[1]}
