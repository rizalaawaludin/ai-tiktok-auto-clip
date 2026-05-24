# AI TikTok Auto Clip

Website AI untuk membuat clip otomatis dari video YouTube menjadi format TikTok/Reels/Shorts.

## Features

- Auto viral moment detection
- Auto subtitle
- Multiple TikTok templates
- 9:16 TikTok format
- Headline auto generation
- AI clip scoring
- Viral audio detection

## Tech Stack

- Python
- FastAPI
- FFmpeg
- Faster Whisper
- HTML/CSS/JS

## Installation

```bash
git clone https://github.com/USERNAME/ai-auto-clip.git
cd ai-auto-clip

python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt

uvicorn app:app --reload
