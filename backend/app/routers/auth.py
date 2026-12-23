from fastapi import APIRouter, Depends, HTTPException

from ..auth import create_access_token, get_current_user, hash_password, verify_password
from ..database import get_connection
from ..schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=TokenResponse)
def register(body: RegisterRequest):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE username = %s", (body.username,))
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="用户名已存在")
            cur.execute(
                "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
                (body.username, hash_password(body.password)),
            )
            user_id = cur.lastrowid
    finally:
        conn.close()
    user = UserOut(id=user_id, username=body.username)
    return TokenResponse(token=create_access_token(user_id), user=user)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, username, password_hash FROM users WHERE username = %s", (body.username,))
            row = cur.fetchone()
    finally:
        conn.close()
    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    user = UserOut(id=row["id"], username=row["username"])
    return TokenResponse(token=create_access_token(row["id"]), user=user)


@router.get("/me", response_model=UserOut)
def me(user: dict = Depends(get_current_user)):
    return UserOut(**user)
