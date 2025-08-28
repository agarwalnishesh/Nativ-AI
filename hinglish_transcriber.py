#!/usr/bin/env python3
"""
Hinglish YouTube Transcriber (Local, Free, Open-Source Only)

Features:
- Downloads audio from a YouTube URL using yt-dlp (requires ffmpeg installed locally)
- Transcribes audio using a local OpenAI Whisper model via the openai-whisper library
- Converts romanized Hindi (Hinglish) words to Devanagari while preserving English words

Dependencies (all free/open-source):
  pip install yt-dlp openai-whisper indic-transliteration langdetect

Notes:
- ffmpeg must be installed and available on PATH for yt-dlp audio extraction.
- Whisper models are downloaded once for local use by the library; no paid API used.
"""

import argparse
import os
import re
import sys
import tempfile
import time
import shutil
from pathlib import Path
from typing import List, Tuple

# Deterministic language detection
from langdetect import detect_langs, DetectorFactory
DetectorFactory.seed = 0

try:
    import yt_dlp
except ImportError as exc:
    print("Error: yt-dlp is not installed. Install with: pip install yt-dlp", file=sys.stderr)
    raise

try:
    import whisper
except ImportError:
    print("Error: openai-whisper is not installed. Install with: pip install openai-whisper", file=sys.stderr)
    raise

try:
    from indic_transliteration import sanscript
    from indic_transliteration.sanscript import transliterate
except ImportError:
    print("Error: indic-transliteration is not installed. Install with: pip install indic-transliteration", file=sys.stderr)
    raise


def ensure_ffmpeg_present() -> None:
    """Check ffmpeg availability on PATH and provide a helpful error if missing."""
    if shutil.which("ffmpeg") is None:
        msg = (
            "ffmpeg not found on PATH.\n"
            "Please install ffmpeg and ensure it's available on your system PATH.\n"
            "Windows: Download from https://ffmpeg.org/ and add bin to PATH.\n"
            "Linux: Use your package manager (e.g., sudo apt install ffmpeg).\n"
            "macOS: brew install ffmpeg.\n"
        )
        print(msg, file=sys.stderr)
        sys.exit(1)


def slugify_filename(text: str, max_length: int = 80) -> str:
    """Create a filesystem-friendly slug from a title."""
    text = re.sub(r"[\s\-]+", " ", text).strip().lower()
    text = re.sub(r"[^a-z0-9\s_\-]", "", text)
    text = re.sub(r"[\s]+", "_", text)
    return text[:max_length] or "audio"


def probe_youtube_info(url: str) -> dict:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(url, download=False)


def download_youtube_audio(url: str, out_dir: Path, base_name: str) -> Path:
    """Download best audio and convert to WAV using ffmpeg via yt-dlp. Returns path to .wav file."""
    out_dir.mkdir(parents=True, exist_ok=True)
    outtmpl = str(out_dir / f"{base_name}.%(ext)s")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "192",
            }
        ],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    wav_path = out_dir / f"{base_name}.wav"
    if not wav_path.exists():
        # Fallback: search for a produced .wav if the template was altered by platform specifics
        candidates = list(out_dir.glob(f"{base_name}*.wav"))
        if not candidates:
            raise FileNotFoundError("Expected WAV file not found after download.")
        return candidates[0]
    return wav_path


def choose_device(preferred: str = "auto") -> str:
    preferred = preferred.lower().strip()
    if preferred in {"cpu", "cuda"}:
        return preferred
    try:
        import torch  # type: ignore
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def transcribe_with_whisper(audio_path: Path, model_name: str, device: str, language: str = "auto") -> dict:
    model = whisper.load_model(model_name, device=device)
    kwargs = {}
    if language and language.lower() != "auto":
        kwargs["language"] = language
    result = model.transcribe(str(audio_path), **kwargs)
    return result


def normalize_roman_for_itrans(word: str) -> str:
    """
    Convert casual romanized Hindi approximations into a closer ITRANS-like form.
    This is heuristic and not perfect but improves transliteration quality.
    """
    original = word
    w = word.strip()
    if not w:
        return w
    # Preserve capitalization for acronyms; work on lowercase copy
    w_lower = w.lower()

    # Long vowels: aa->A, ee/ii->I, oo/uu->U
    # Order matters to avoid double replacements
    w_lower = re.sub(r"aa", "A", w_lower)
    w_lower = re.sub(r"(ee|ii)", "I", w_lower)
    w_lower = re.sub(r"(oo|uu)", "U", w_lower)

    # Common digraphs preserved in ITRANS style
    # No change needed for kh, gh, ch, jh, th, dh, ph, bh, sh

    # Handle retroflex vs dental approximations (very rough)
    # Use 'T', 'D', 'N' for retroflex if uppercase hinted by patterns; otherwise keep dental
    # We skip heavy handling to avoid harming common cases

    # ai/au diphthongs are already compatible with ITRANS

    return w_lower


def is_latin_word(token: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z][A-Za-z']*", token))


def is_number(token: str) -> bool:
    return bool(re.fullmatch(r"[0-9]+", token))


def detect_language_code(text: str) -> Tuple[str, float]:
    """Return (lang, probability) from langdetect; defaults to ('unknown', 0.0) on failure."""
    try:
        langs = detect_langs(text)
        if not langs:
            return ("unknown", 0.0)
        top = max(langs, key=lambda x: x.prob)
        return (top.lang, float(top.prob))
    except Exception:
        return ("unknown", 0.0)


def hinglish_to_devanagari(text: str, en_threshold: float = 0.70) -> str:
    """
    Convert romanized Hindi words in Latin script to Devanagari while keeping English words.
    Uses langdetect to decide per-token language; heuristic normalization for ITRANS.
    """
    tokens = re.findall(r"[A-Za-z']+|[0-9]+|\s+|[^\w\s]", text)
    out: List[str] = []
    for tok in tokens:
        if tok.isspace() or is_number(tok) or not re.search(r"\w", tok):
            out.append(tok)
            continue

        if is_latin_word(tok):
            lang, prob = detect_language_code(tok)
            if lang == "en" and prob >= en_threshold:
                out.append(tok)
            else:
                # Assume Hindi in roman letters; try transliteration via ITRANS
                itrans_like = normalize_roman_for_itrans(tok)
                try:
                    dev = transliterate(itrans_like, sanscript.ITRANS, sanscript.DEVANAGARI)
                    out.append(dev)
                except Exception:
                    # Fallback: keep original token
                    out.append(tok)
        else:
            # Non-Latin word: leave as is
            out.append(tok)

    result = "".join(out)
    # Fix spacing around common punctuation: remove space before , . ! ? ; :
    result = re.sub(r"\s+([,.;:!?])", r"\1", result)
    # Ensure a space after punctuation if followed by a letter/number (except certain cases)
    result = re.sub(r"([,.;:!?])(\S)", r"\1 \2", result)
    # Collapse multiple spaces
    result = re.sub(r"\s{2,}", " ", result).strip()
    return result


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def main() -> None:
    parser = argparse.ArgumentParser(description="Transcribe Hinglish YouTube videos locally and convert Hindi to Devanagari.")
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("--model", default="small", choices=[
        "tiny", "tiny.en", "base", "base.en", "small", "small.en", "medium", "medium.en", "large", "large-v2", "large-v3"
    ], help="Whisper model size (local). Larger models are more accurate but slower.")
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"], help="Compute device selection.")
    parser.add_argument("--language", default="auto", help="Force language for Whisper (e.g., 'hi', 'en', or 'auto').")
    parser.add_argument("--output-dir", default="outputs", help="Directory to store outputs.")
    parser.add_argument("--keep-audio", action="store_true", help="Keep downloaded audio file.")
    parser.add_argument("--no-transliterate", action="store_true", help="Do not convert romanized Hindi to Devanagari.")
    args = parser.parse_args()

    ensure_ffmpeg_present()

    out_dir = Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # Probe first to get clean name
    info = probe_youtube_info(args.url)
    title = info.get("title") or "audio"
    video_id = info.get("id") or str(int(time.time()))
    base_name = f"{slugify_filename(title)}_{video_id}"

    print(f"[1/4] Downloading audio for: {title}")
    audio_path = download_youtube_audio(args.url, out_dir, base_name)
    print(f"       Saved audio: {audio_path}")

    device = choose_device(args.device)
    print(f"[2/4] Loading Whisper model '{args.model}' on device: {device}")
    result = transcribe_with_whisper(audio_path, args.model, device=device, language=args.language)

    raw_text = (result.get("text") or "").strip()
    if not raw_text:
        print("Transcription produced empty text.", file=sys.stderr)
        sys.exit(2)

    original_txt_path = out_dir / f"{base_name}_whisper.txt"
    write_text(original_txt_path, raw_text)
    print(f"[3/4] Wrote Whisper transcript: {original_txt_path}")

    if args.no_transliterate:
        print("[4/4] Skipping transliteration as requested.")
        if not args.keep_audio:
            try:
                audio_path.unlink()
            except OSError:
                pass
        return

    print("[4/4] Converting romanized Hindi to Devanagari while preserving English...")
    devanagari_text = hinglish_to_devanagari(raw_text)
    devanagari_txt_path = out_dir / f"{base_name}_devanagari.txt"
    write_text(devanagari_txt_path, devanagari_text)
    print(f"       Wrote Devanagari transcript: {devanagari_txt_path}")

    if not args.keep_audio:
        try:
            audio_path.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()



