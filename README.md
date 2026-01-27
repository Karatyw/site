# Gesture Fullstack (Frontend + Backend)

Это проект "камера в браузере → отправка кадров на backend → распознавание жестов → показ фото".

## Жесты (без чисел)
OPEN_PALM, FIST, THUMBS_UP, THUMBS_DOWN, PEACE, OK, ROCK, SHAKA, ILY, POINT

## Запуск локально

### 1) Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Открой: http://127.0.0.1:8000

> Важно: камера работает на localhost без https (в большинстве браузеров localhost считается secure context).

### 2) Скачать нормальные фото жестов (не эмодзи)

По умолчанию в `static/images/` лежат простые PNG-заглушки (чтобы всё запускалось сразу).
Чтобы заменить на фото с Wikimedia Commons:

```bash
python scripts/download_images.py
```

Скрипт скачает JPG и положит в `static/images/` (имена совпадают с жестами).

## Деплой
Так как тут тяжёлый Python (MediaPipe), проще:
- backend: Render / Fly.io / Railway (docker или обычный python)
- frontend: Vercel / Netlify (как статика), и в `fetch()` поменять URL на твой backend

