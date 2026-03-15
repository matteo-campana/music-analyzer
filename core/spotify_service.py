from __future__ import annotations

import base64
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib import error, parse, request


@dataclass(frozen=True)
class SpotifyCredentials:
    client_id: str
    client_secret: str


class SpotifyService:
    def __init__(
        self,
        credentials_file: Path,
        spotdl_command: str = "spotdl",
    ):
        self.credentials_file = credentials_file
        self.spotdl_command = spotdl_command

    def save_credentials(self, client_id: str, client_secret: str) -> None:
        normalized_id = client_id.strip()
        normalized_secret = client_secret.strip()
        if not normalized_id or not normalized_secret:
            raise ValueError("Spotify client ID and secret are required")

        self.credentials_file.parent.mkdir(parents=True, exist_ok=True)
        self.credentials_file.write_text(
            json.dumps(
                {
                    "client_id": normalized_id,
                    "client_secret": normalized_secret,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def load_credentials(self) -> SpotifyCredentials | None:
        if not self.credentials_file.exists():
            return None

        try:
            payload = json.loads(self.credentials_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

        client_id = str(payload.get("client_id", "")).strip()
        client_secret = str(payload.get("client_secret", "")).strip()
        if not client_id or not client_secret:
            return None
        return SpotifyCredentials(client_id=client_id, client_secret=client_secret)

    def validate_credentials(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
        timeout_seconds: int = 15,
    ) -> tuple[bool, str]:
        effective_id = (client_id or "").strip()
        effective_secret = (client_secret or "").strip()

        if not effective_id or not effective_secret:
            stored = self.load_credentials()
            if stored is None:
                return False, "No Spotify credentials configured."
            effective_id = stored.client_id
            effective_secret = stored.client_secret

        basic_token = base64.b64encode(
            f"{effective_id}:{effective_secret}".encode("utf-8")
        ).decode("ascii")
        body = parse.urlencode({"grant_type": "client_credentials"}).encode("utf-8")
        token_request = request.Request(
            url="https://accounts.spotify.com/api/token",
            data=body,
            headers={
                "Authorization": f"Basic {basic_token}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )

        try:
            with request.urlopen(token_request, timeout=timeout_seconds) as response:
                parsed_response = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            return False, f"Spotify authentication failed (HTTP {exc.code})."
        except error.URLError:
            return False, "Spotify authentication failed due to a network error."
        except json.JSONDecodeError:
            return False, "Spotify authentication failed: invalid response payload."

        if not parsed_response.get("access_token"):
            return False, "Spotify authentication failed: access token missing."
        return True, "Spotify credentials are valid."

    def download(
        self,
        spotify_url: str,
        output_root: Path,
        audio_format: str = "mp3",
    ) -> str:
        normalized_url = spotify_url.strip()
        if not normalized_url:
            raise ValueError("Spotify URL is required")

        credentials = self.load_credentials()
        if credentials is None:
            raise RuntimeError(
                "Spotify credentials not configured. Run Spotify login first."
            )

        output_root.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env["SPOTIPY_CLIENT_ID"] = credentials.client_id
        env["SPOTIPY_CLIENT_SECRET"] = credentials.client_secret

        completed = subprocess.run(
            [
                self.spotdl_command,
                "download",
                normalized_url,
                "--output",
                str(output_root),
                "--format",
                audio_format,
            ],
            check=False,
            capture_output=True,
            text=True,
            env=env,
        )

        if completed.returncode != 0:
            message = (completed.stderr or completed.stdout or "").strip()
            raise RuntimeError(f"spotDL download failed: {message}")

        return (completed.stdout or "Download completed.").strip()
