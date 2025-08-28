# Nativ-AI: Hinglish Transcription Pipeline

A powerful, local-first pipeline for transcribing Hindi-English mixed content from YouTube videos with high accuracy.

## 🚀 Features

- **YouTube Channel Processing**: Extract and transcribe top videos from any YouTube channel
- **Hinglish Support**: Perfect handling of mixed Hindi-English speech
- **Local + Cloud Hybrid**: Uses local tools with Deepgram's Nova-3 multilingual model
- **Unicode Conversion**: Converts Unicode escape sequences to proper Devanagari script
- **Batch Processing**: Process up to 100 videos from a channel in one run
- **Clean Output**: Formatted transcripts with proper paragraph structure

## 📋 Prerequisites

- Python 3.8+
- FFmpeg (for audio processing)
- Deepgram API key (free tier available)

## 🛠️ Installation

1. Clone the repository:
```bash
git clone https://github.com/agarwalnishesh/Nativ-AI.git
cd Nativ-AI
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Install FFmpeg:
   - **Windows**: `winget install Gyan.FFmpeg`
   - **Linux**: `sudo apt install ffmpeg`
   - **macOS**: `brew install ffmpeg`

4. Set your Deepgram API key:
```bash
export DEEPGRAM_API_KEY="your_api_key_here"
```

## 🎯 Usage

### Single Video Transcription
```bash
# Process a single YouTube video
python unicode_transcript_converter.py video_deepgram.json output.txt
```

### Batch Channel Processing
```bash
# Process top 100 videos from a channel
python channel_batch_transcriber.py "https://www.youtube.com/@channelname"

# Process top 10 videos only
python channel_batch_transcriber.py "https://www.youtube.com/@channelname" --max-videos 10

# Custom output directory
python channel_batch_transcriber.py "https://www.youtube.com/@channelname" --output-dir "my_transcripts"
```

## 📁 Core Files

- `channel_batch_transcriber.py` - Main pipeline for batch processing YouTube channels
- `unicode_transcript_converter.py` - Converts Deepgram JSON to clean transcripts
- `hinglish_transcriber.py` - Original local-only pipeline (alternative approach)

## 🔄 Pipeline Flow

```
YouTube Channel → Top Videos → Audio Extraction → Deepgram Transcription → Unicode Conversion → Clean Transcripts
```

1. **Extract top videos** from YouTube channel (sorted by popularity)
2. **Download audio** using yt-dlp and convert to WAV
3. **Transcribe** using Deepgram Nova-3 multilingual model
4. **Convert Unicode escapes** to proper Hindi Devanagari script
5. **Format and clean** transcripts with proper paragraphs

## 📊 Output

For each video, you get:
- `videoID_title_transcript.txt` - Clean formatted transcript
- `videoID_title_deepgram.json` - Raw Deepgram API response (optional)

## 🌟 Examples

**Input**: Mixed Hinglish speech
> "Hi guys welcome to my channel आज हम बात करेंगे AI के बारे में"

**Output**: Clean formatted transcript
> Hi guys welcome to my channel आज हम बात करेंगे AI के बारे में

## 🛡️ Privacy & Cost

- **Local processing**: Audio extraction and formatting done locally
- **API usage**: Only transcription sent to Deepgram (encrypted)
- **Cost-effective**: Deepgram free tier includes significant monthly credits
- **No data retention**: Audio files automatically cleaned up after processing

## 🤝 Contributing

Contributions welcome! Please read our contributing guidelines and submit pull requests.

## 📄 License

MIT License - see LICENSE file for details.

## 🔗 Related

Built for processing Hindi-English mixed content from Indian creators, podcasts, and educational content.
