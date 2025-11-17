import os
import shutil
from functools import lru_cache
from pathlib import Path

from django.conf import settings


def _normalize_candidate(candidate):
    """
    Return a usable ffmpeg path from an arbitrary candidate string/path.
    """
    if not candidate:
        return None

    candidate_path = Path(candidate).expanduser()

    if candidate_path.is_file():
        return str(candidate_path)

    if candidate_path.is_dir():
        for binary_name in ("ffmpeg.exe", "ffmpeg"):
            maybe_binary = candidate_path / binary_name
            if maybe_binary.is_file():
                return str(maybe_binary)

    return None


@lru_cache(maxsize=1)
def get_ffmpeg_path():
    """
    Locate the ffmpeg executable, checking env vars, PATH and bundled directories.
    """
    env_candidates = [
        os.environ.get("FFMPEG_PATH"),
        os.environ.get("FFMPEG_BINARY"),
        os.environ.get("FFMPEG_HOME"),
    ]

    base_dir = Path(getattr(settings, "BASE_DIR", Path(__file__).resolve().parents[2]))
    bundled_candidates = [
        base_dir / "ffmpeg" / "bin",
        base_dir / "ffmpeg",
    ]

    candidate_paths = []

    for env_value in env_candidates:
        if env_value:
            candidate_paths.append(env_value)

    which_path = shutil.which("ffmpeg")
    if which_path:
        candidate_paths.append(which_path)

    for bundle in bundled_candidates:
        candidate_paths.append(bundle)
        # also check direct binary paths (bin/ffmpeg etc.)
        candidate_paths.append(bundle / "ffmpeg")
        candidate_paths.append(bundle / "ffmpeg.exe")
        candidate_paths.append(bundle / "bin" / "ffmpeg")
        candidate_paths.append(bundle / "bin" / "ffmpeg.exe")

    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles")
        if program_files:
            candidate_paths.append(Path(program_files) / "ffmpeg" / "bin")

    for candidate in candidate_paths:
        normalized = _normalize_candidate(candidate)
        if normalized:
            return normalized

    return None


def ffmpeg_available():
    return get_ffmpeg_path() is not None


def build_ffmpeg_cmd(*args):
    binary = get_ffmpeg_path()
    if not binary:
        raise FileNotFoundError(
            "ffmpeg executable was not found. Install ffmpeg or set FFMPEG_PATH."
        )
    return [binary, *args]


