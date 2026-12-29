# squareCat-server

길고양이 사진을 **네모냥이**로 바꿔 주는 서버. Python 3.13, FastAPI.
앱은 [squareCat-app](https://github.com/welikeWatermelon/squareCat-app)에 있다.

지금은 **가짜 그림**으로 동작한다. 사진의 평균색으로 채운 얼굴을 돌려준다. Gemini와 DB는 아직 연결하지 않았다.

## 실행

모두 내 Windows 컴퓨터의 PowerShell에서, 이 폴더 안에서 친다.

처음 한 번:

```powershell
winget install astral-sh.uv   # 설치한 뒤 PowerShell을 새로 연다
uv sync                       # Python 3.13과 라이브러리까지 받는다
Copy-Item .env.example .env
uv run pre-commit install     # 커밋할 때 자동 검사
```

매번:

```powershell
uv run fastapi dev app/main.py
```

확인: 브라우저에서 http://localhost:8000/docs 를 열면 사진을 올려 볼 수 있다.

| 명령 | 하는 일 |
|---|---|
| `uv run pytest` | 테스트 |
| `uv run ruff check --fix .` | 린트하고 고칠 수 있는 것은 고치기 |
| `uv run ruff format .` | 모양 맞추기 |
| `uv run mypy app tests` | 타입 검사 |
| `uv run lint-imports` | 부르는 방향 검사 |

## API (초안)

`POST /v1/adoptions` — 고양이 사진 1장을 네모냥이로 바꾼다.

| 보내는 것 | 내용 |
|---|---|
| `X-Device-Id` 헤더 | 앱이 만든 UUID |
| `photo` (multipart) | JPEG 또는 PNG, 10MB까지 |

```json
{
  "look": {
    "pattern": "tabby",
    "baseColor": "#E9CFA6",
    "markColor": "#C99A62",
    "patchColor": "#C99A62",
    "chestColor": "#FBF3E4",
    "ears": "pointy",
    "headWidth": "normal",
    "accessory": "none",
    "accessoryColor": null,
    "charmColor": null
  },
  "faceImage": "머리 앞면에 입힐 정사각형 PNG (base64)",
  "remainingToday": 2
}
```

오류는 항상 `{"code": "DAILY_LIMIT_REACHED", "detail": "..."}` 모양이다. 전체 코드는 [`app/errors.py`](app/errors.py)에 있다.

- 기기마다 하루 3마리까지. 한국 시간 자정에 초기화하고, 그리기에 실패하면 횟수를 돌려준다.
- 사진은 저장하지 않는다. 촬영 위치(EXIF)를 지우고 줄인 뒤에만 그림 서비스로 넘긴다.

## 구조

```
app/
├── main.py            앱 조립
├── config.py          환경변수
├── errors.py          오류 코드와 문구
├── error_handlers.py  오류 응답 모양
├── clock.py           현재 시각
├── health/            서버 상태 확인
└── adoptions/         입양 (사진 → 네모냥이)
```

| 바꿀 것 | 볼 곳 |
|---|---|
| 그림을 그리는 방법 | `adoptions/artist.py` |
| 하루 횟수 저장 | `adoptions/quota.py` |
| 하루가 바뀌는 시각 | `adoptions/domain.py` |
| 사진 크기 제한 | `adoptions/photo.py` |
| 응답 모양 | `adoptions/schemas.py` |

코드 규칙은 [`docs/conventions.md`](docs/conventions.md)에 있다.

## 출시 전에 할 것

- Gemini 연결 (`CatArtist` 구현 추가)
- 횟수를 DB에 저장. 지금은 서버를 다시 켜면 지워진다.
- 기기 확인. 지금은 `X-Device-Id`를 바꾸면 하루 제한을 피할 수 있다.
