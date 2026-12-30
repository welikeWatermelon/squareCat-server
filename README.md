# squareCat-server

길고양이 사진을 **네모냥이**로 바꿔 주는 서버. Python 3.13, FastAPI.
앱은 [squareCat-app](https://github.com/welikeWatermelon/squareCat-app)에 있다.

`.env`에 Gemini API 키가 있으면 진짜 얼굴을 그리고, 없으면 사진의 평균색으로 채운 **가짜 그림**을 돌려준다.

> Gemini 연결은 가짜 HTTP 응답으로만 테스트했다. 진짜 키로는 아직 불러 보지 않았다.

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

## Gemini 켜기

1. https://aistudio.google.com/apikey 에서 키를 만든다. 그림 모델은 유료 요금제에서만 되므로 결제 설정이 필요하다.
2. `.env`의 `GEMINI_API_KEY=` 뒤에 키를 적고 서버를 다시 켠다. `.env`는 git에 올라가지 않는다.
3. 돈이 드는 호출은 고양이 1마리마다 2번이다. 사진 확인과 생김새 뽑기(`GEMINI_VISION_MODEL`), 얼굴 그리기(`GEMINI_IMAGE_MODEL`). 진짜 고양이가 아니면 첫 번째에서 멈춘다.

그림의 느낌은 `app/adoptions/prompts.py`의 글만 고치면 바뀐다.

## API

`GET /v1/adoptions/quota` — 오늘 더 입양할 수 있는 수. `X-Device-Id` 헤더를 보내면 `{"remainingToday": 2, "dailyLimit": 3}`을 준다.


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

- 기기마다 하루 3마리까지, 서버 전체로는 하루 300마리까지(`.env`에서 바꾼다). 한국 시간 자정에 초기화하고, 그리기에 실패하거나 고양이가 없으면 횟수를 돌려준다.
- 얼굴을 그리기 전에 진짜 고양이인지 먼저 확인한다. 고양이로 분장한 사람, 다른 동물, 그림, 인형은 `NOT_A_CAT`이다. 음란하거나 잔인한 사진은 고양이가 함께 있어도 `PHOTO_NOT_ALLOWED`로 막고, 이때는 횟수를 돌려주지 않는다. 기준은 `adoptions/prompts.py`의 `READING_PROMPT`에 있다.
- 얼굴을 그리는 데 28초가 넘으면 `ARTIST_UNAVAILABLE`로 끝내고 횟수를 돌려준다. 앱은 30초를 기다리므로, 서버가 먼저 끝나야 횟수만 줄어드는 일이 없다.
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
| 그림의 느낌 | `adoptions/prompts.py` |
| Gemini를 부르는 방법 | `adoptions/gemini.py` |
| 하루 횟수 저장 | `adoptions/quota.py` |
| 하루가 바뀌는 시각 | `adoptions/domain.py` |
| 사진 크기 제한 | `adoptions/photo.py` |
| 응답 모양 | `adoptions/schemas.py` |

코드 규칙은 [`docs/conventions.md`](docs/conventions.md)에 있다.

## 출시 전에 할 것

- 진짜 길고양이 사진으로 닮은 정도, 비용, 시간 확인
- 기기 확인(App Attest). 지금은 `X-Device-Id`를 바꾸면 하루 제한을 피할 수 있다. 그래도 서버 전체 한도가 있어 비용은 정해진 만큼만 든다.
- 배포할 곳 정하기. 횟수를 SQLite 파일에 저장하므로 서버는 한 대로 둔다. 여러 대가 필요해지면 `AdoptionQuota`를 PostgreSQL로 바꾼다.
