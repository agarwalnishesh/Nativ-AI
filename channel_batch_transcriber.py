#!/usr/bin/env python3
"""
YouTube Channel Batch Transcriber

This script takes a YouTube channel URL, finds the top 5 videos from the channel,
and processes them all through the complete transcription pipeline:
1. Extract top 5 videos from channel
2. Download audio for each video as WAV
3. Transcribe each using Deepgram Nova-3 multilingual
4. Convert Unicode escapes to clean Hindi-English transcripts

Usage:
    python channel_batch_transcriber.py "CHANNEL_URL"
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Tuple
import requests

# Import our existing converter
try:
    from unicode_transcript_converter import process_json_file
except ImportError:
    print("Error: unicode_transcript_converter.py not found in current directory", file=sys.stderr)
    sys.exit(1)


def get_channel_top_videos(channel_url: str, max_videos: int = 100) -> List[Tuple[str, str, str]]:
    """
    Extract top videos from a YouTube channel using yt-dlp.
    Returns list of (video_id, title, url) tuples.
    """
    print(f"🔍 Extracting top {max_videos} videos from channel...")
    
    try:
        # Use yt-dlp to get channel info and video list
        cmd = [
            sys.executable, '-m', 'yt_dlp',
            '--flat-playlist',
            '--print', '%(id)s|%(title)s|%(url)s',
            '--playlist-end', str(max_videos),
            channel_url + '/videos?view=0&sort=p&flow=grid'  # Sort by popularity (top videos)
        ]
        
        print(f"Running: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        
        videos = []
        for line in result.stdout.strip().split('\n'):
            if '|' in line:
                parts = line.split('|', 2)
                if len(parts) >= 3:
                    video_id, title, url = parts
                    videos.append((video_id.strip(), title.strip(), url.strip()))
        
        print(f"✅ Found {len(videos)} videos:")
        for i, (vid_id, title, url) in enumerate(videos, 1):
            print(f"  {i}. {title[:60]}...")
        
        return videos
        
    except subprocess.CalledProcessError as e:
        print(f"Error extracting videos: {e}", file=sys.stderr)
        print(f"stdout: {e.stdout}", file=sys.stderr)
        print(f"stderr: {e.stderr}", file=sys.stderr)
        return []
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        return []


def download_audio(video_url: str, output_path: Path) -> bool:
    """
    Download audio from a YouTube video and convert to WAV.
    """
    try:
        print(f"📥 Downloading audio: {video_url}")
        
        # Ensure ffmpeg is in PATH
        ffmpeg_dir = r"C:\Users\sonua\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-7.1.1-full_build\bin"
        env = os.environ.copy()
        if ffmpeg_dir not in env.get('PATH', ''):
            env['PATH'] = ffmpeg_dir + ';' + env.get('PATH', '')
        
        cmd = [
            sys.executable, '-m', 'yt_dlp',
            '-f', 'bestaudio/best',
            '--no-playlist',
            '-o', str(output_path.with_suffix('.%(ext)s')),
            '--extract-audio',
            '--audio-format', 'wav',
            '--audio-quality', '0',
            video_url
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, env=env)
        
        # Check if WAV file was created
        wav_path = output_path.with_suffix('.wav')
        if wav_path.exists():
            file_size = wav_path.stat().st_size / (1024 * 1024)  # MB
            print(f"✅ Audio downloaded: {wav_path.name} ({file_size:.1f} MB)")
            return True
        else:
            print(f"❌ WAV file not found: {wav_path}")
            return False
            
    except subprocess.CalledProcessError as e:
        print(f"❌ Error downloading audio: {e}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"❌ Unexpected error downloading audio: {e}", file=sys.stderr)
        return False


def transcribe_with_deepgram(audio_path: Path, output_path: Path, api_key: str) -> bool:
    """
    Transcribe audio file using Deepgram Nova-3 multilingual model.
    """
    try:
        print(f"🎤 Transcribing: {audio_path.name}")
        
        # Prepare curl command
        url = "https://api.deepgram.com/v1/listen"
        params = {
            'smart_format': 'true',
            'model': 'nova-3',
            'language': 'multi',
            'punctuate': 'true',
            'paragraphs': 'true'
        }
        
        headers = {
            'Authorization': f'Token {api_key}',
            'Content-Type': 'audio/wav'
        }
        
        # Read audio file
        with open(audio_path, 'rb') as f:
            audio_data = f.read()
        
        print(f"   Uploading {len(audio_data) / (1024*1024):.1f} MB to Deepgram...")
        
        # Make request
        response = requests.post(url, params=params, headers=headers, data=audio_data, timeout=300)
        
        if response.status_code == 200:
            # Save JSON response
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(response.json(), f, ensure_ascii=False, indent=2)
            
            print(f"✅ Transcription saved: {output_path.name}")
            return True
        else:
            print(f"❌ Deepgram API error {response.status_code}: {response.text}", file=sys.stderr)
            return False
            
    except requests.exceptions.Timeout:
        print(f"❌ Transcription timed out for {audio_path.name}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"❌ Error transcribing {audio_path.name}: {e}", file=sys.stderr)
        return False


def process_channel(channel_url: str, output_dir: Path, api_key: str, max_videos: int = 5):
    """
    Main function to process a YouTube channel.
    """
    print("=" * 80)
    print("🎬 YouTube Channel Batch Transcriber")
    print("=" * 80)
    
    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Step 1: Get top videos from channel
    videos = get_channel_top_videos(channel_url, max_videos)
    if not videos:
        print("❌ No videos found or error extracting videos")
        return
    
    print(f"\n📋 Processing {len(videos)} videos...")
    
    successful_transcripts = []
    failed_videos = []
    
    for i, (video_id, title, video_url) in enumerate(videos, 1):
        print(f"\n{'='*50}")
        print(f"📹 Video {i}/{len(videos)}: {title[:50]}...")
        print(f"🔗 URL: {video_url}")
        print(f"{'='*50}")
        
        # Create safe filename
        safe_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        safe_title = safe_title[:50]  # Limit length
        base_name = f"{i:02d}_{video_id}_{safe_title}"
        
        # Define file paths
        audio_path = output_dir / f"{base_name}.wav"
        json_path = output_dir / f"{base_name}_deepgram.json"
        transcript_path = output_dir / f"{base_name}_transcript.txt"
        
        try:
            # Step 2: Download audio
            if not download_audio(video_url, audio_path):
                failed_videos.append((title, "Audio download failed"))
                continue
            
            # Step 3: Transcribe with Deepgram
            if not transcribe_with_deepgram(audio_path, json_path, api_key):
                failed_videos.append((title, "Transcription failed"))
                continue
            
            # Step 4: Convert to clean transcript
            print(f"🔄 Converting to clean transcript...")
            if process_json_file(json_path, transcript_path):
                successful_transcripts.append((title, transcript_path))
                print(f"✅ Complete: {transcript_path.name}")
            else:
                failed_videos.append((title, "Unicode conversion failed"))
            
            # Optional: Clean up large audio file to save space
            try:
                audio_path.unlink()
                print(f"🗑️  Cleaned up audio file: {audio_path.name}")
            except:
                pass
                
        except Exception as e:
            print(f"❌ Error processing video: {e}", file=sys.stderr)
            failed_videos.append((title, str(e)))
            continue
        
                    # Brief pause between videos to be nice to APIs and manage rate limits
            if i < len(videos):
                time.sleep(5)  # Increased pause for full videos (larger uploads)
    
    # Final summary
    print(f"\n{'='*80}")
    print("📊 BATCH PROCESSING SUMMARY")
    print(f"{'='*80}")
    print(f"✅ Successful transcripts: {len(successful_transcripts)}")
    for title, path in successful_transcripts:
        print(f"   📄 {title[:60]}... → {path.name}")
    
    if failed_videos:
        print(f"\n❌ Failed videos: {len(failed_videos)}")
        for title, reason in failed_videos:
            print(f"   ⚠️  {title[:60]}... → {reason}")
    
    print(f"\n📁 All outputs saved to: {output_dir}")
    print("🎉 Batch processing complete!")


def main():
    parser = argparse.ArgumentParser(
        description="Process top videos from a YouTube channel through the complete transcription pipeline"
    )
    parser.add_argument("channel_url", help="YouTube channel URL")
    parser.add_argument("--max-videos", type=int, default=100, help="Number of top videos to process (default: 100)")
    parser.add_argument("--output-dir", default="channel_outputs", help="Output directory (default: channel_outputs)")
    parser.add_argument("--api-key", help="Deepgram API key (or set DEEPGRAM_API_KEY env var)")
    
    args = parser.parse_args()
    
    # Get API key
    api_key = args.api_key or os.environ.get('DEEPGRAM_API_KEY')
    if not api_key:
        print("Error: Deepgram API key required. Use --api-key or set DEEPGRAM_API_KEY environment variable.", file=sys.stderr)
        sys.exit(1)
    
    output_dir = Path(args.output_dir)
    
    try:
        process_channel(args.channel_url, output_dir, api_key, args.max_videos)
    except KeyboardInterrupt:
        print("\n⚠️  Processing interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Fatal error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
