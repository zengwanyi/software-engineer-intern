import os

import httpx
import time


def parse_image(case_id: str, image_ref: str) -> dict:
    base_url = os.environ.get("OCR_BASE_URL", "http://127.0.0.1:9100")
    timeout = float(os.environ.get("OCR_TIMEOUT_SECONDS", "2"))

    response = httpx.post(
        f"{base_url.rstrip('/')}/ocr/parse",
        json={"case_id": case_id, "image_ref": image_ref},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()

RETRY_DELAYS = (0.5, 1.0)


def parse_with_retry(case_id: str, image_ref: str, *, sleep=time.sleep) -> dict:
    for delay in RETRY_DELAYS:
        try:
            return parse_image(case_id, image_ref)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 500:
                raise
        except httpx.TransportError:
            # 包括读取超时和连接失败。
            pass

        sleep(delay)

    return parse_image(case_id, image_ref)