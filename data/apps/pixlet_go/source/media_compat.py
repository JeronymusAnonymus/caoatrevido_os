"""Compatibilidade multimédia para sites com áudio/vídeo e streaming."""

from __future__ import annotations

import os
from typing import Optional


class MediaCompatManager:
    """Ajusta o perfil do browser para sites com conteúdo multimédia."""

    MEDIA_DOMAINS = (
        "youtube.com",
        "youtu.be",
        "vimeo.com",
        "player.vimeo.com",
        "twitch.tv",
        "soundcloud.com",
        "streamable.com",
        "dailymotion.com",
        "facebook.com",
        "instagram.com",
        "twitter.com",
        "x.com",
        "netflix.com",
        "primevideo.com",
        "disneyplus.com",
        "hulu.com",
        "spotify.com",
        "bandcamp.com",
        "mixcloud.com",
    )

    def __init__(self, storage_path: Optional[str] = None):
        self.storage_path = storage_path or os.path.join(os.getcwd(), "local_data")
        os.makedirs(self.storage_path, exist_ok=True)

    def detect_media_site(self, url: str) -> bool:
        if not url:
            return False
        lowered = url.lower()
        return any(domain in lowered for domain in self.MEDIA_DOMAINS)

    def configure_profile(self, profile) -> bool:
        if profile is None:
            return False

        try:
            if hasattr(profile, "setHttpCacheType"):
                profile.setHttpCacheType("disk")
            if hasattr(profile, "setCachePath"):
                profile.setCachePath(self.storage_path)
            if hasattr(profile, "setPersistentStoragePath"):
                profile.setPersistentStoragePath(self.storage_path)
            if hasattr(profile, "setAllowRunningInsecureContent"):
                profile.setAllowRunningInsecureContent(True)
            if hasattr(profile, "setAllowUniversalAccessFromFileUrls"):
                profile.setAllowUniversalAccessFromFileUrls(True)
            if hasattr(profile, "setAllowFileAccessFromFileUrls"):
                profile.setAllowFileAccessFromFileUrls(True)
            return True
        except Exception:
            return False

    def prepare_for_url(self, url: str, profile) -> bool:
        if not self.detect_media_site(url):
            return False
        return self.configure_profile(profile)
