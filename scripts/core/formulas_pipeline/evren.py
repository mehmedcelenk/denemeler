"""Seri EVREN çağrıları ve JSON yanıtları."""
import json
import time

MODELS = ('deepseek-v4.1-flash', 'qwen3.8-flash-next')


def request(client, model, prompt):
    for attempt in range(5):
        try:
            content, _ = client.chat_completion(
                [{'role': 'user', 'content': prompt}], model=model, temperature=0.1,
                max_tokens=8192, thinking=False)
            text = content.strip()
            if text.startswith('```'):
                text = text.split('\n', 1)[1].rsplit('```', 1)[0]
            return json.loads(text)
        except RuntimeError as exc:
            if '503' not in str(exc) and '429' not in str(exc) and 'hız sınırı' not in str(exc):
                raise
            if attempt == 4:
                raise
            time.sleep(min(60, 5 * 2 ** attempt))
