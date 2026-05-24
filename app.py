import os
import uuid
import math
import re
import subprocess
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from faster_whisper import WhisperModel

app = FastAPI()

os.makedirs("videos", exist_ok=True)
os.makedirs("clips", exist_ok=True)
os.makedirs("templates", exist_ok=True)

app.mount("/clips", StaticFiles(directory="clips"), name="clips")
templates = Jinja2Templates(directory="templates")

VIDEO_STYLE = {

    "background_color": "white",

    "headline": {
        "enabled": True,
        "font_size": 52,
        "font_color": "black",
        "y": 70,
        "max_chars": 45,
        "box_height": 260
    },

    "subtitle": {
        "enabled": True,
        "font_size": 18,
        "margin_bottom": 110
    },

    "video": {
        "width": 1080,
        "height": 1920
    }

}

VIRAL_WORDS = [
    "gila", "lucu", "kocak", "ngakak", "anjir", "wow", "serius",
    "ternyata", "fakta", "rahasia", "bahaya", "viral", "parah",
    "mengejutkan", "tidak nyangka", "epic", "mantap"
]

def run_command(cmd):
    subprocess.run(cmd, check=True)

def clean_path(path):
    return path.replace("\\", "/").replace(":", "\\:")

def srt_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def score_text(text):
    lower = text.lower()
    score = len(text.split())

    for word in VIRAL_WORDS:
        if word in lower:
            score += 25

    if "?" in text:
        score += 8
    if "!" in text:
        score += 10

    if re.search(r"wkwk|haha|hehe|(ha){2,}", lower):
        score += 30

    return score

def download_video(url, video_path):
    run_command([
        "yt-dlp",
        "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/mp4/best",
        "--merge-output-format", "mp4",
        "-o", video_path,
        url
    ])

def extract_audio(video_path, audio_path):
    run_command([
        "ffmpeg", "-y",
        "-i", video_path,
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        audio_path
    ])

def transcribe(audio_path):
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, info = model.transcribe(audio_path, language="id")

    data = []
    for seg in segments:
        text = seg.text.strip()
        if text:
            data.append({
                "start": float(seg.start),
                "end": float(seg.end),
                "text": text,
                "score": score_text(text)
            })

    return data, float(info.duration)

def choose_best_moments(segments, duration):
    clips_per_hour = 5
    total_clips = max(1, math.ceil((duration / 3600) * clips_per_hour))

    ranked = sorted(segments, key=lambda x: x["score"], reverse=True)

    selected = []
    min_distance = 180

    for seg in ranked:
        start = max(0, seg["start"] - 10)

        too_close = False
        for chosen in selected:
            chosen_start = max(0, chosen["start"] - 10)
            if abs(start - chosen_start) < min_distance:
                too_close = True
                break

        if not too_close:
            selected.append(seg)

        if len(selected) >= total_clips:
            break

    return sorted(selected, key=lambda x: x["start"])

def make_srt(segments, clip_start, clip_end, srt_path):
    lines = []
    index = 1

    for seg in segments:

        if seg["end"] >= clip_start and seg["start"] <= clip_end:

            start = max(0, seg["start"] - clip_start)
            end = min(clip_end - clip_start, seg["end"] - clip_start)

            lines.append(str(index))

            lines.append(
                f"{srt_time(start)} --> {srt_time(end)}"
            )

            words = seg["text"].split()

            text = " ".join(words[:8])

            lines.append(text)

            lines.append("")

            index += 1

    with open(srt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

def create_clip(
    video_path,
    segments,
    moment,
    number,
    use_subtitle=True,
    use_headline=True,
    template_style="repurpose"
):
    clip_start = max(0, moment["start"] - 10)

    base_duration = (moment["end"] - moment["start"]) * 2.2
    clip_duration = max(30, min(60, int(base_duration)))

    clip_end = clip_start + clip_duration

    clip_file = f"clip_{number}_{uuid.uuid4().hex[:6]}.mp4"
    srt_file = f"subtitle_{number}_{uuid.uuid4().hex[:6]}.srt"

    clip_path = os.path.join("clips", clip_file)
    srt_path = os.path.join("clips", srt_file)

    make_srt(segments, clip_start, clip_end, srt_path)

    subtitle_path = clean_path(srt_path)

    headline_text = moment["text"][:45]
    headline_text = headline_text.replace("'", "").replace(":", "").replace(",", "")

    headline_filter = ""
    subtitle_filter = ""

    # TEMPLATE 1: REPURPOSE
    if template_style == "repurpose":
        background_color = "0xdddddd"

        if use_headline:
            headline_filter = (
                "drawbox=x=80:y=110:w=920:h=120:color=black:t=fill,"
                "drawtext=text='" + headline_text + "':"
                "fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
                "fontcolor=white:"
                "fontsize=48:"
                "x=(w-text_w)/2:"
                "y=145,"
            )

        subtitle_style = (
            "Fontsize=20,"
            "PrimaryColour=&H00FFFFFF&,"
            "OutlineColour=&H000000&,"
            "BorderStyle=1,"
            "Outline=2,"
            "Alignment=2,"
            "MarginV=150"
        )

    # TEMPLATE 2: WHITE TEXT
    elif template_style == "white_text":
        background_color = "white"

        if use_headline:
            headline_filter = (
                "drawtext=text='" + headline_text + "':"
                "fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
                "fontcolor=black:"
                "fontsize=46:"
                "x=(w-text_w)/2:"
                "y=140,"
            )

        subtitle_style = (
            "Fontsize=20,"
            "PrimaryColour=&H00000000&,"
            "OutlineColour=&H00FFFFFF&,"
            "BorderStyle=1,"
            "Outline=2,"
            "Alignment=2,"
            "MarginV=150"
        )

    # TEMPLATE 3: BLACK BAR
    elif template_style == "black_bar":
        background_color = "0xeeeeee"

        if use_headline:
            headline_filter = (
                "drawbox=x=30:y=690:w=1020:h=130:color=black@0.95:t=fill,"
                "drawtext=text='" + headline_text + "':"
                "fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
                "fontcolor=white:"
                "fontsize=58:"
                "x=(w-text_w)/2:"
                "y=720,"
            )

        subtitle_style = (
            "Fontsize=20,"
            "PrimaryColour=&H00FFFFFF&,"
            "OutlineColour=&H000000&,"
            "BorderStyle=1,"
            "Outline=2,"
            "Alignment=2,"
            "MarginV=150"
        )

    else:
        background_color = "0xdddddd"
        subtitle_style = (
            "Fontsize=20,"
            "PrimaryColour=&H00FFFFFF&,"
            "OutlineColour=&H000000&,"
            "BorderStyle=1,"
            "Outline=2,"
            "Alignment=2,"
            "MarginV=150"
        )

    if use_subtitle:
        subtitle_filter = (
            f",subtitles='{subtitle_path}':force_style='"
            + subtitle_style +
            "'"
        )

    vf_filter = (
        "scale=1080:1920:force_original_aspect_ratio=decrease,"
        f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:{background_color},"
        + headline_filter
        + "null"
        + subtitle_filter
    )

    run_command([
        "ffmpeg", "-y",
        "-ss", str(clip_start),
        "-i", video_path,
        "-t", str(clip_duration),
        "-vf", vf_filter,
        "-c:v", "libx264",
        "-c:a", "aac",
        "-preset", "fast",
        clip_path
    ])

    return {
        "file": clip_file,
        "text": moment["text"],
        "score": moment["score"],
        "duration": int(clip_duration)
    }

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "clips": [],
            "error": None
        }
    )

@app.post("/generate", response_class=HTMLResponse)
def generate(
    request: Request,
    url: str = Form(...),
    template_style: str = Form("repurpose"),
    use_subtitle: str = Form(None),
    use_headline: str = Form(None)
):
    use_subtitle_bool = use_subtitle == "on"
    use_headline_bool = use_headline == "on"

    try:
        job_id = uuid.uuid4().hex[:8]

        video_path = f"videos/video_{job_id}.mp4"
        audio_path = f"videos/audio_{job_id}.wav"

        download_video(url, video_path)
        extract_audio(video_path, audio_path)

        segments, duration = transcribe(audio_path)

        if not segments:
            raise Exception("Transkrip kosong. Video mungkin tidak memiliki audio yang jelas.")

        moments = choose_best_moments(segments, duration)

        clips = []

        for i, moment in enumerate(moments, start=1):
            clips.append(create_clip(
                video_path,
                segments,
                moment,
                i,
                use_subtitle=use_subtitle_bool,
                use_headline=use_headline_bool,
                template_style=template_style
            ))

        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "clips": clips,
                "duration": round(duration / 60, 2),
                "error": None
            }
        )

    except Exception as e:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "clips": [],
                "error": str(e)
            }
        )
