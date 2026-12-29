# squareCat-server

- 코드를 쓰기 전에 `docs/conventions.md`를 읽고 따른다.
- 끝내기 전에 `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy app tests`, `uv run lint-imports`, `uv run pytest`를 모두 통과시킨다.
- `noqa`, `type: ignore`로 검사를 끄지 않는다. 규칙이 맞지 않으면 먼저 물어본다.
- API 모양을 바꾸면 테스트와 README의 API 절을 같이 고친다. 앱(squareCat-app)이 이 모양에 맞춰져 있다.
- API 키, 비밀번호, 토큰은 코드와 문서에 적지 않고 환경변수로만 쓴다.
- 사용자의 사진을 저장하거나 로그에 남기지 않는다.
- `main`에 바로 커밋하지 않는다. 브랜치를 만들고 PR로 합친다.
