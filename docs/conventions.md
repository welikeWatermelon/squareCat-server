# 서버 컨벤션

직접 만든 규칙이 아니라 널리 쓰이는 가이드와 도구의 기본값을 따른다.
기본값과 다르게 정한 것은 이유를 함께 적는다.

## 1. 폴더와 파일

- **기능마다 폴더 하나.** `routers/`, `services/`처럼 기술 이름으로 나누지 않는다. 입양에 관한 것은 `app/adoptions/`에 다 있다.
- 여러 기능이 쓰는 것(`config.py`, `errors.py`, `clock.py`)만 `app/` 바로 아래에 둔다.
- 필요해질 때 파일을 만든다. 빈 파일을 미리 만들어 두지 않는다.

| 파일 | 하는 일 |
|---|---|
| `router.py` | HTTP 요청을 받아 서비스 하나를 부른다 |
| `schemas.py` | 응답 모양 (pydantic) |
| `dependencies.py` | 어떤 구현을 끼울지 정한다 (`Depends`) |
| `service.py` | 업무 흐름 |
| `domain.py` | 타입과 규칙. 표준 라이브러리와 pydantic의 타입 표시만 쓴다 |
| `artist.py`, `quota.py` | 바꿔 끼울 바깥 서비스와 저장소 |
| `gemini.py`, `prompts.py` | Gemini로 그리는 구현과 보낼 글 |
| `tests/<기능>/test_*.py` | 테스트. `app/`과 같은 폴더 모양 |

## 2. 역할

- 부르는 방향은 `router → dependencies → service, gemini → artist, photo, quota, prompts → domain` 한쪽이다.
- **라우터**는 HTTP만 안다. 업무 규칙을 넣지 않는다.
- **서비스**는 HTTP를 모른다. FastAPI를 import하지 않는다.
- `Protocol`은 **구현이 둘 이상이 될 것에만** 만든다. 지금은 그림(가짜, Gemini), 횟수(SQLite, 나중에 PostgreSQL), 시계(테스트)뿐이다.

## 3. 코드

- 이름은 PEP 8을 따른다. 함수와 변수는 `snake_case`, 클래스는 `PascalCase`, 상수는 `UPPER_SNAKE_CASE`.
- 모든 함수에 타입을 적는다. `Any`를 쓰지 않는다.
- 이름으로 설명한다. 주석은 **왜** 그렇게 했는지만 적는다.
- 환경변수는 `app/config.py`에서만 읽고, 서버를 켤 때 검사한다.
- 현재 시각은 `Clock`으로 얻는다. 테스트에서 시각을 바꿀 수 있다.
- `async def` 안에서 오래 걸리는 동기 작업을 하지 않는다. 이미지 처리는 `asyncio.to_thread`로 넘긴다.
- `print` 대신 `logging.getLogger(__name__)`을 쓴다.

## 4. API

- 주소는 `/v1/복수명사`. JSON 이름은 앱(C#)에 맞춰 camelCase로 쓴다.
- 사용자에게 알려줄 오류는 `raise ApiError(ErrorCode.이름)`으로 던진다. 상태와 문구는 `errors.py` 한곳에 있다.
- 오류 응답은 항상 `{"code": "...", "detail": "..."}`이다. 앱은 `code`로 구분한다.
- 처리할 수 있을 때만 잡는다. 예상하지 못한 오류는 `error_handlers.py`가 한 번만 기록한다.

## 5. 테스트

- 이름은 결과를 문장으로 쓴다. 예: `test_그리기에_실패하면_횟수를_돌려준다`
- 바깥 서비스와 시계만 `app.dependency_overrides`로 바꾼다. 나머지는 실제 코드를 지난다.

## 6. Git

- `main`은 항상 동작한다. `feat/...`, `fix/...` 브랜치에서 작업하고 PR로 합친다.
- 커밋은 [Conventional Commits](https://www.conventionalcommits.org/ko/v1.0.0/) 형식이다. 설명은 한국어로 쓴다.

```
feat(adoptions): Gemini로 얼굴을 그린다
fix(adoptions): 자정에 횟수가 초기화되지 않던 문제를 고친다
```

## 7. 자동으로 검사하는 것

커밋할 때(pre-commit)와 GitHub(CI)에서 검사한다.

| 규칙 | 도구 |
|---|---|
| 모양, import 순서, 이름, 흔한 버그, 보안, 복잡도 | Ruff |
| 타입 | mypy strict |
| 부르는 방향, 서비스가 HTTP를 모르는지 | import-linter |
| 커밋 메시지 | conventional-pre-commit (커밋할 때만) |

## 8. 기본값과 다르게 정한 것

- **`src/` 대신 `app/`.** 아래 가이드는 `src/`를 쓴다. FastAPI 공식 문서가 `app/`을 쓰고 `from app...`이 읽기 쉬워서 골랐다.
- **설정 클래스는 하나.** 가이드는 기능마다 나누기를 권한다. 값이 적어 합쳐 두었고, 기능별 설정이 많아지면 나눈다.
- **동기 `TestClient`.** 가이드는 비동기 클라이언트를 권한다. 테스트에서 직접 `await`할 것이 아직 없다. DB를 붙일 때 바꾼다.
- **잘못된 요청은 422 대신 400.** 앱이 오류를 `code` 하나로만 구분하게 하려고 모양을 통일했다.

## 9. 참고한 자료

- [FastAPI Best Practices](https://github.com/zhanymkanov/fastapi-best-practices) (기능별 폴더, 의존성, 테스트)
- [FastAPI 공식 문서, Bigger Applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [PEP 8](https://peps.python.org/pep-0008/) (이름)
- 같은 원칙을 쓰는 [maebsi-server의 컨벤션](https://github.com/welikeWatermelon/maebsi-server/blob/main/docs/conventions.md)
