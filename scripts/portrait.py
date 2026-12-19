"""Render a silent 9:16 framing proof from a reviewed shot. Coordinates are fractions."""
import argparse
import subprocess


def framing(mode, x=.5, y=.5, end_x=None, end_y=None, duration=3):
    if mode == "blur":
        return ("[0:v]split=2[b][f];[b]scale=1080:1920:force_original_aspect_ratio=increase,"
                "crop=1080:1920,boxblur=32:2,eq=brightness=-0.22:saturation=0.7[bg];"
                "[f]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
                "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]")
    if mode != "crop" or duration <= 0:
        raise ValueError("Check framing or duration")
    def axis(a, b, dimension, size):
        b = a if b is None else b
        if not (0 <= a <= 1 and 0 <= b <= 1):
            raise ValueError("Expected normalized focal points")
        return f"'clip({dimension}*({a}+({b}-{a})*t/{duration})-{size}/2,0,{dimension}-{size})'"
    return ("[0:v]setpts=PTS-STARTPTS,scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920:" + axis(x,end_x,"iw",1080) + ":" +
            axis(y,end_y,"ih",1920) + ",setsar=1[v]")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--mode", choices=["crop","blur"], default="crop")
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--seconds", type=float, default=3)
    p.add_argument("--focus", type=float, nargs=2, default=[.5,.5])
    p.add_argument("--to", type=float, nargs=2, default=[None,None])
    a = p.parse_args()
    if not 0 < a.seconds <= 900 or not a.start >= 0:
        p.error("Invalid time range")
    graph = framing(a.mode,*a.focus,*a.to,a.seconds)
    subprocess.run(["ffmpeg","-v","error","-n","-ss",str(a.start),"-i",a.source,
                    "-filter_complex",graph,"-map","[v]","-an","-t",str(a.seconds),
                    "-pix_fmt","yuv420p","-c:v","libx264","-preset","veryfast",
                    "-movflags","+faststart",a.output],check=True)
