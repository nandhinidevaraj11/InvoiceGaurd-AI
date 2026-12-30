from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.extraction import GeminiExtractor
from app.services.storage import SupabaseStorage


def get_storage(settings: Settings = Depends(get_settings)):
    return SupabaseStorage(settings)


def get_extractor(settings: Settings = Depends(get_settings)):
    return GeminiExtractor(settings)
