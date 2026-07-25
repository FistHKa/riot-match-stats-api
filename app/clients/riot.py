import asyncio
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import settings


class RiotApiError(Exception):
    pass


class RiotAuthError(RiotApiError):
    pass


class RiotNotFoundError(RiotApiError):
    pass


class RiotClient:
    def __init__(self) -> None:
        timeout = httpx.Timeout(
            connect=10.0,
            read=30.0,
            write=10.0,
            pool=10.0,
        )

        self.client = httpx.AsyncClient(
            timeout=timeout,
            headers={
                "X-Riot-Token": settings.riot_api_key.get_secret_value(),
            },
        )

        self.platform_base_url = (
            f"https://{settings.riot_platform_region}.api.riotgames.com"
        )
        self.regional_base_url = (
            f"https://{settings.riot_regional_region}.api.riotgames.com"
        )

        self.semaphore = asyncio.Semaphore(5)

    async def close(self) -> None:
        await self.client.aclose()

    async def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        max_retries: int = 3,
    ) -> Any:
        for attempt in range(max_retries + 1):
            try:
                async with self.semaphore:
                    response = await self.client.request(
                        method,
                        url,
                        params=params,
                    )
            except httpx.TimeoutException as exc:
                if attempt < max_retries:
                    await asyncio.sleep(2**attempt)
                    continue

                raise RiotApiError(
                    "Riot API request timed out after retries"
                ) from exc

            except httpx.RequestError as exc:
                if attempt < max_retries:
                    await asyncio.sleep(2**attempt)
                    continue

                raise RiotApiError(
                    "Riot API network request failed after retries"
                ) from exc

            if response.status_code == 200:
                return response.json()

            if response.status_code in {401, 403}:
                raise RiotAuthError(
                    "Riot API key is invalid or expired"
                )

            if response.status_code == 404:
                raise RiotNotFoundError(
                    "Riot resource not found"
                )

            if response.status_code == 429:
                if attempt < max_retries:
                    retry_after = int(
                        response.headers.get("Retry-After", "1")
                    )
                    await asyncio.sleep(retry_after)
                    continue

                raise RiotApiError(
                    "Riot API rate limit exceeded after retries"
                )

            if 500 <= response.status_code < 600:
                if attempt < max_retries:
                    await asyncio.sleep(2**attempt)
                    continue

                raise RiotApiError(
                    f"Riot API server error: {response.status_code}"
                )

            raise RiotApiError(
                f"Unexpected Riot API error: {response.status_code}"
            )

        raise RiotApiError(
            "Riot API request failed after retries"
        )

    async def get_account_by_riot_id(
        self,
        *,
        game_name: str,
        tag_line: str,
    ) -> dict[str, Any]:
        encoded_game_name = quote(game_name, safe="")
        encoded_tag_line = quote(tag_line, safe="")

        url = (
            f"{self.regional_base_url}"
            f"/riot/account/v1/accounts/by-riot-id/"
            f"{encoded_game_name}/{encoded_tag_line}"
        )

        return await self._request("GET", url)

    async def get_summoner_by_puuid(
        self,
        *,
        puuid: str,
    ) -> dict[str, Any]:
        url = (
            f"{self.platform_base_url}"
            f"/lol/summoner/v4/summoners/by-puuid/"
            f"{puuid}"
        )

        return await self._request("GET", url)

    async def get_ranked_entries_by_puuid(
        self,
        *,
        puuid: str,
    ) -> list[dict[str, Any]]:
        url = (
            f"{self.platform_base_url}"
            f"/lol/league/v4/entries/by-puuid/"
            f"{puuid}"
        )

        data = await self._request("GET", url)
        return data if isinstance(data, list) else []

    async def get_match_ids_by_puuid(
        self,
        *,
        puuid: str,
        count: int = 20,
        queue: int = 420,
    ) -> list[str]:
        url = (
            f"{self.regional_base_url}"
            f"/lol/match/v5/matches/by-puuid/"
            f"{puuid}/ids"
        )

        params = {
            "count": count,
            "queue": queue,
        }

        data = await self._request("GET", url, params=params)
        return data if isinstance(data, list) else []

    async def get_match_detail(
        self,
        *,
        match_id: str,
    ) -> dict[str, Any]:
        url = (
            f"{self.regional_base_url}"
            f"/lol/match/v5/matches/"
            f"{match_id}"
        )

        data = await self._request("GET", url)
        return data if isinstance(data, dict) else {}
