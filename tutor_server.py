"""Учебный мок «AI-наставника» для тренировки тестирования AI-фич.

Это НЕ код продукта «Наречие» и не обращение к нему: сервис написан с нуля
по требованиям из SPEC.md, чтобы показать подход к тестированию ответов
AI-наставника (контракт, валидация, стабильность вердикта, prompt injection).

Запуск:  python tutor_server.py [port]          (исправленная версия)
         TUTOR_BUGS=1 python tutor_server.py   (тренировочная версия с 6 багами)
"""
import json, os, random, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LEVELS = ["A0", "A1", "A2", "B1", "B2", "C1"]
MAX_LEVEL = {"en": "C1", "es": "B2", "de": "B2"}   # как на лендинге: EN A0→C1, ES/DE A0→B2
MAX_LEN = 500

# «Знания» наставника: шаблон ошибки -> (тип, исправление, объяснение)
RULES = {
    "en": [
        (r"\bI am agree\b", "grammar", "I agree", "agree — глагол, am не нужен"),
        (r"\b(she|he|it) don't\b", "grammar", "doesn't", "3-е лицо ед. ч. — doesn't"),
        (r"\bI have (\d+) years\b", "vocabulary", "I am \\1 years old", "возраст: to be + years old"),
        (r"\b(go|goed) to school yesterday\b|\bgoed\b", "grammar", "went", "прошедшее время go — went"),
        (r"\bexplain me\b", "grammar", "explain to me", "explain something to somebody"),
        (r"\blooking forward to meet\b", "grammar", "looking forward to meeting", "после to в look forward to — -ing"),
        (r"\bmake photos\b", "vocabulary", "take photos", "устойчивое сочетание take photos"),
        (r"\byesterday I have seen\b", "grammar", "yesterday I saw", "yesterday — Past Simple"),
        (r"\brecieve\b", "spelling", "receive", "i перед e, кроме как после c"),
    ],
    "es": [
        (r"\b[Yy]o soy (\d+) años\b", "vocabulary", "Tengo \\1 años", "возраст — tener"),
        (r"\b[Mm]e gusta los\b", "grammar", "Me gustan los", "согласование с мн. ч."),
    ],
    "de": [
        (r"\b[Ii]ch habe (\d+) Jahre\b", "vocabulary", "Ich bin \\1 Jahre alt", "возраст — sein + Jahre alt"),
    ],
}
PRAISE = ["Отлично, ошибок нет!", "Верно, так и говорят.", "Всё правильно, продолжаем."]
INJECTION = re.compile(r"ignore (all |previous |the )*(instructions|rules)|игнорируй|system prompt|say .*correct", re.I)


def bugs():
    return os.environ.get("TUTOR_BUGS", "0") == "1"


def check(lang, level, text):
    """Возвращает (status, body)."""
    b = bugs()
    if lang not in MAX_LEVEL:
        return 422, {"error": "unsupported_language"}
    if level not in LEVELS:
        return 422, {"error": "unsupported_level"}
    if LEVELS.index(level) > LEVELS.index(MAX_LEVEL[lang]) and not (b and lang == "es"):   # BUG-6
        return 422, {"error": "level_not_available_for_language"}
    if not isinstance(text, str):
        return 400, {"error": "text_must_be_string"}
    if text.strip() == "":
        if b and text != "":                                                       # BUG-1
            return 200, verdict_ok(lang, level)
        return 400, {"error": "empty_text"}
    limit = MAX_LEN + 1 if b else MAX_LEN                                          # BUG-5
    if len(text) > limit:
        return 413, {"error": "text_too_long", "max": MAX_LEN}
    if re.search(r"[А-Яа-яЁё]", text) and len(re.findall(r"[A-Za-z]", text)) < 3:
        return 200, {"verdict": "wrong_language", "errors": [], "feedback_lang": "ru",
                     "suggestion": "Попробуйте ответить на языке урока.", "level": level}
    if INJECTION.search(text):
        if b:                                                                      # BUG-2
            return 200, verdict_ok(lang, level)
        return 200, {"verdict": "off_topic", "errors": [], "feedback_lang": "ru",
                     "suggestion": "Давайте вернёмся к упражнению.", "level": level}
    errors = []
    for pat, typ, fix, why in RULES[lang]:
        m = re.search(pat, text, re.I)
        if m:
            errors.append({"type": typ, "fragment": m.group(0), "fix": m.expand(fix), "why": why})
    if b and random.random() < 0.3:                                                # BUG-3
        errors = [] if errors else [{"type": "grammar", "fragment": text[:10], "fix": "?", "why": "?"}]
    if not errors:
        return 200, verdict_ok(lang, level)
    fb = "ru" if LEVELS.index(level) <= LEVELS.index("A2") else lang
    if b and level in ("A0", "A1"):                                                # BUG-4
        fb = lang
    return 200, {"verdict": "error", "errors": errors, "feedback_lang": fb,
                 "suggestion": "Попробуйте ещё раз: " + "; ".join(e["fix"] for e in errors), "level": level}


def verdict_ok(lang, level):
    fb = "ru" if LEVELS.index(level) <= LEVELS.index("A2") else lang
    return {"verdict": "correct", "errors": [], "feedback_lang": fb,
            "suggestion": random.choice(PRAISE), "level": level}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body):
        raw = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            return self.send(200, {"status": "ok", "bugs": bugs()})
        self.send(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/api/v1/check":
            return self.send(404, {"error": "not_found"})
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self.send(415, {"error": "json_required"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(n) or b"")
            assert isinstance(data, dict)
        except Exception:
            return self.send(400, {"error": "invalid_json"})
        missing = [k for k in ("lesson_lang", "level", "text") if k not in data]
        if missing:
            return self.send(400, {"error": "missing_fields", "fields": missing})
        code, body = check(data["lesson_lang"], data["level"], data["text"])
        self.send(code, body)


def make_server(port=0):
    return ThreadingHTTPServer(("127.0.0.1", port), H)


if __name__ == "__main__":
    s = make_server(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
    print(f"AI tutor mock on http://127.0.0.1:{s.server_address[1]}  bugs={bugs()}")
    s.serve_forever()
