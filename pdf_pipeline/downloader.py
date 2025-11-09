import httpx
import asyncio
import logging
from typing import Optional, List

logger = logging.getLogger(__name__)


async def download_pdf(client: httpx.AsyncClient, url: str) -> Optional[bytes]:
    """
    Asynchronously downloads a single PDF from a URL with retry logic.
    Accepts an httpx.AsyncClient as an argument.
    """
    attempts = 3
    for i in range(attempts):
        try:
            response = await client.get(url)
            response.raise_for_status()

            if "application/pdf" not in response.headers.get("Content-Type", ""):
                logger.warning(f"URL {url} did not return a PDF. Content-Type: {response.headers.get('Content-Type')}")
                return None

            logger.info(f"Successfully downloaded {url}")
            return response.content

        except httpx.RequestError as e:
            logger.warning(f"Network error downloading {url} (Attempt {i + 1}/{attempts}): {e}")
            await asyncio.sleep(2 ** i)
        except Exception as e:
            logger.error(f"Unexpected error downloading {url}: {e}")
            return None

    logger.error(f"Failed to download {url} after {attempts} attempts.")
    return None