"""ffmpeg 인자 목록 만들기 (순수 함수). 경로는 out/날짜/ 기준 상대 경로로 써서 이스케이프를 피한다."""

from __future__ import annotations

FPS = 30
# libass 기본 PlayResY=288 기준 값. 1920 높이에서 아래 약 300px 위에 자막 상자.
SUBTITLE_STYLE = ("FontName=Pretendard,FontSize=13,PrimaryColour=&H00FFFFFF,"
                  "BackColour=&H99000000,BorderStyle=3,Outline=6,Shadow=0,"
                  "Alignment=2,MarginV=55")


def concat_list(images: list[str], durations: list[float]) -> str:
    """concat demuxer 목록. 마지막 그림은 한 번 더 적어야 마지막 길이가 지켜진다."""
    if len(images) != len(durations) or not images:
        raise ValueError("그림 수와 길이 수가 다르거나 비어 있음")
    for name in images:
        if "'" in name or "\n" in name:
            raise ValueError(f"쓸 수 없는 파일 이름: {name}")
    lines = []
    for name, dur in zip(images, durations):
        lines += [f"file '{name}'", f"duration {dur:.3f}"]
    lines.append(f"file '{images[-1]}'")
    return "\n".join(lines) + "\n"


def video_cmd(list_file: str, audio: str, srt: str | None, fonts_dir: str, out: str) -> list[str]:
    vf = "scale=1080:1920,format=yuv420p"
    if srt:
        vf += f",subtitles={srt}:fontsdir={fonts_dir}:force_style='{SUBTITLE_STYLE}'"
    return [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", list_file,
        "-i", audio,
        "-vf", vf, "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart",
        out,
    ]
