import os

import firebase_admin
from firebase_admin import auth
from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

bearer = HTTPBearer(auto_error=False)


def get_firebase_app():
    try:
        return firebase_admin.get_app()
    except ValueError:
        return firebase_admin.initialize_app(
            options={
                "projectId": os.getenv(
                    "FIREBASE_PROJECT_ID",
                    "veritime-61aad",
                )
            }
        )


def require_firebase_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer
    ),
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Googleログインが必要です",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        decoded = auth.verify_id_token(
            credentials.credentials,
            app=get_firebase_app(),
        )
    except auth.CertificateFetchError as exc:
        raise HTTPException(
            status_code=503,
            detail="認証サービスとの通信に失敗しました",
        ) from exc
    except (
        auth.InvalidIdTokenError,
        auth.ExpiredIdTokenError,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=401,
            detail="ログイン情報が無効または期限切れです",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return decoded["uid"]
