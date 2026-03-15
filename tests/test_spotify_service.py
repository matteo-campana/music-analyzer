from __future__ import annotations

from pathlib import Path

import core.spotify_service as spotify_module
from core.spotify_service import SpotifyService


def test_save_and_load_credentials(tmp_path: Path):
    credentials_file = tmp_path / "spotify_credentials.json"
    service = SpotifyService(credentials_file=credentials_file)

    service.save_credentials("client-id", "client-secret")
    loaded = service.load_credentials()

    assert loaded is not None
    assert loaded.client_id == "client-id"
    assert loaded.client_secret == "client-secret"


def test_download_invokes_spotdl_with_credentials(tmp_path: Path, monkeypatch):
    credentials_file = tmp_path / "spotify_credentials.json"
    output_root = tmp_path / "downloads"
    service = SpotifyService(credentials_file=credentials_file, spotdl_command="spotdl")
    service.save_credentials("client-id", "client-secret")

    captured: dict = {}

    def fake_run(args, check, capture_output, text, env):
        captured["args"] = args
        captured["env"] = env

        class Result:
            returncode = 0
            stdout = "download completed"
            stderr = ""

        return Result()

    monkeypatch.setattr(spotify_module.subprocess, "run", fake_run)

    result = service.download(
        "https://open.spotify.com/track/abc123",
        output_root,
        audio_format="mp3",
    )

    assert result == "download completed"
    assert captured["args"][0] == "spotdl"
    assert captured["args"][1] == "download"
    assert captured["args"][2] == "https://open.spotify.com/track/abc123"
    assert captured["env"]["SPOTIPY_CLIENT_ID"] == "client-id"
    assert captured["env"]["SPOTIPY_CLIENT_SECRET"] == "client-secret"


def test_download_requires_url(tmp_path: Path):
    credentials_file = tmp_path / "spotify_credentials.json"
    service = SpotifyService(credentials_file=credentials_file)
    service.save_credentials("client-id", "client-secret")

    try:
        service.download("   ", tmp_path / "downloads")
    except ValueError as exc:
        assert "Spotify URL is required" in str(exc)
    else:
        raise AssertionError("Expected ValueError for missing Spotify URL")
