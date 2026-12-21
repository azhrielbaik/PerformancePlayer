"""Disk-backed detection, association, then H.264 rendering for local football clips."""
from collections import defaultdict, deque
from fractions import Fraction
from pathlib import Path
import json
import subprocess as sp
import time
from functools import lru_cache
import hashlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import onnxruntime as ort
from bytetrack import ByteTrack, iou

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models/yolo11n.onnx"
SHA = "97272f5b10646d50a4ecb6a1db661f7f89fb0c0de1cee0a347eca12c91b7392a"
INPUT_OPTIONS = ["-protocol_whitelist", "file", "-format_whitelist", "mov,avi,matroska,webm"]


@lru_cache(1)
def detector():
    if not MODEL.is_file() or hashlib.sha256(MODEL.read_bytes()).hexdigest() != SHA:
        raise ValueError("Model YOLO11n belum lengkap. Jalankan Mulai.bat untuk memasangnya.")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    return ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])


def detect(image):
    session = detector()
    w,h = image.size
    ratio = 640 / max(w,h)
    nw,nh = round(w*ratio),round(h*ratio)
    left,top = (640-nw)//2,(640-nh)//2
    square = Image.new("RGB",(640,640),(114,114,114))
    square.paste(image.resize((nw,nh),Image.Resampling.BILINEAR),(left,top))
    pixels = np.asarray(square,dtype=np.float32).transpose(2,0,1)[None] / 255
    pred = session.run(None,{session.get_inputs()[0].name:pixels})[0][0]
    rows = pred.T if pred.shape[0]==84 else pred
    rows = rows[rows[:,4] >= .1]
    rows = rows[rows[:,4:].argmax(axis=1)==0, :5].copy()
    rows[:,:2] -= [left,top]
    rows[:,:4] /= ratio
    rows[:,:2] -= rows[:,2:4]/2
    rows[:,2:4] += rows[:,:2]
    rows[:,:4] = np.clip(rows[:,:4], 0, [w,h,w,h])
    rows = rows[rows[:,4].argsort()[::-1]]
    result = []
    while len(rows) and len(result) < 100:
        result.append(rows[0].tolist())
        rows = rows[1:][iou(rows[:1], rows[1:])[0] < .55]
    return result


def probe(path):
    raw = sp.run(["ffprobe","-v","error",*INPUT_OPTIONS,"-select_streams","v:0","-show_streams",
                  "-show_format","-of","json",str(path)],capture_output=True)
    try:
        meta = json.loads(raw.stdout)
        stream = meta["streams"][0]
        w,h = stream["width"],stream["height"]
        for data in stream.get("side_data_list",[]):
            if data.get("rotation",0) % 180:
                w,h = h,w
        fps = Fraction(stream["avg_frame_rate"] if stream.get("avg_frame_rate","0/0")!="0/0" else stream["r_frame_rate"])
        duration = float(stream.get("duration") or meta["format"].get("duration") or 0)
        if not 0 < fps <= 240 or min(w,h)<16 or w*h>4096*2160:
            raise ValueError
        return w,h,fps,duration,stream["codec_name"]
    except (ValueError,ZeroDivisionError,IndexError,KeyError,TypeError):
        raise ValueError("Video tidak terbaca. Gunakan video valid hingga 4K dan 240 FPS.")


def frames(path, width, height, rate):
    command = ["ffmpeg","-v","error","-nostdin",*INPUT_OPTIONS,
               "-i",str(path),"-map","0:v:0","-vf",f"fps={rate}","-pix_fmt","rgb24","-f","rawvideo","-"]
    reader = sp.Popen(command,stdout=sp.PIPE)
    size = width*height*3
    try:
        while data := reader.stdout.read(size):
            if len(data)!=size:
                raise ValueError("Frame video tidak lengkap.")
            yield Image.frombytes("RGB",(width,height),data)
        if reader.wait():
            raise ValueError("FFmpeg gagal membaca video.")
    finally:
        reader.stdout.close()
        if reader.poll() is None:
            reader.kill()
            reader.wait()


def render(folder, path, rate, count, width, height, progress):
    font = ImageFont.truetype(str(ROOT/"pitchtrack/dist/inter.ttf"), max(12,round(width/61)))
    if hasattr(font, "set_variation_by_name"):
        font.set_variation_by_name("Bold")
    stroke = max(2,round(width/460))
    trails = defaultdict(lambda:deque(maxlen=max(3,round(float(rate)*1.25))))
    colors = {}
    last = {}
    output = folder/"tracking.mp4"
    cmd = ["ffmpeg","-y","-nostdin","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}",
           "-r",str(rate),"-i","-",*INPUT_OPTIONS,"-i",str(path),"-map","0:v:0","-map","1:a:0?","-c:a","aac",
           "-vf","pad=ceil(iw/2)*2:ceil(ih/2)*2","-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast",
           "-crf","18","-movflags","+faststart",str(output)]
    writer = sp.Popen(cmd,stdin=sp.PIPE)
    best = -1
    try:
        with (folder/"tracks.ndjson").open() as tracks:
            for idx,img in enumerate(frames(path,width,height,rate)):
                row = json.loads(next(tracks))
                draw = ImageDraw.Draw(img,"RGBA")
                for obj in row["players"]:
                    key = obj.get("personId",obj["id"])
                    x,y,r,b = [round(v) for v in obj["bbox"]]
                    if r<=x or b<=y:
                        continue
                    if "team" in obj:
                        colors[key] = {"A": (53,223,255), "B": (255,221,49)}.get(obj["team"],(220,195,255))
                    elif key not in colors:
                        # Two contrasting markers based on initial shirt tint, not a team classifier.
                        crop = img.crop((x+(r-x)//4,y+(b-y)//5,r-(r-x)//4,y+max(1,(b-y)//2)))
                        red,green,blue = crop.resize((1,1)).getpixel((0,0))
                        colors[key] = (255,221,49) if green>blue*1.35 or red>blue*1.2 else (53,223,255)
                    color = colors[key]
                    if idx-last.get(key,idx)>3:
                        trails[key].clear()
                    last[key] = idx
                    points = trails[key]
                    points.append(((x+r)//2,b))
                    for j in range(1,len(points)):
                        draw.line((points[j-1],points[j]),fill=(*color,round(230*j/len(points))),width=stroke+1)
                    draw.rectangle((x,y,r,b),outline=color,width=stroke)
                    label = str(obj["id"])
                    if obj.get('number'):
                        label += f" · {obj['team']} #{obj['number']}"
                    tw = max(round(font.size*1.5),round(font.getlength(label)+stroke*4))
                    th = int(font.size*1.32)
                    tx,ty = max(0,min(width-tw,(x+r-tw)//2)),max(0,y-th)
                    draw.rounded_rectangle((tx,ty,tx+tw,ty+th),radius=stroke,fill=color)
                    draw.text((tx+tw/2,ty+th/2),label,fill=(10,23,37),font=font,anchor="mm")
                score = len(row["players"]) if idx >= min(count//3,int(rate)) else 0
                if score > best:
                    best = score
                    img.save(folder/"cover.jpg",quality=94)
                writer.stdin.write(img.tobytes())
                progress(idx+1)
        writer.stdin.close()
        if writer.wait() or idx+1 != count:
            raise ValueError("Render video gagal. Periksa FFmpeg dan kapasitas disk.")
    finally:
        if writer.poll() is None:
            writer.kill()
            writer.wait()


def analyze(folder, job, save):
    path = folder/("input"+job["ext"])
    start = time.monotonic()
    times = job["times"][:1]
    w,h,rate,duration,codec = probe(path)
    fps = float(rate)
    estimate = max(1,round(fps*duration))
    save(width=w, height=h, fps=round(fps,3), duration=duration, frames=estimate, current=0)
    tick = 0

    def update(n):
        nonlocal tick
        now = time.monotonic()
        if now-tick>.3:
            tick = now
            base,end = {1:(5,65),2:(65,70)}[len(times)]
            save(current=n, progress=min(end-1,base+int((end-base)*n/estimate)))

    def advance(stage):
        nonlocal start
        times.append(time.monotonic()-start)
        start = time.monotonic()
        save(stage=stage, progress={2:65,3:70}[stage], times=times.copy(), current=0,
             frames=estimate, duration=estimate/fps)

    count = 0
    raw = folder/"detections.ndjson"
    with raw.open("w") as out:
        for count, img in enumerate(frames(path,w,h,rate),1):
            if count==1:
                img.save(folder/"poster.jpg",quality=90)
                save(poster=True)
            out.write(json.dumps(detect(img))+"\n")
            update(count)
    if count==0 or (duration>2 and count < estimate*.9):
        raise ValueError("Video kosong atau terpotong. Periksa berkas dan unggah ulang.")
    estimate = count
    advance(2)
    tracker = ByteTrack(fps)
    ids = set()
    meta = dict(source=job["name"],width=w,height=h,fps=fps,frame_count=count,
                detector="YOLO11n COCO person",tracker="ByteTrack",bbox_format="xyxy_px")
    with raw.open() as src, (folder/"observations.cache").open("w",encoding="utf-8") as out:
        out.write(json.dumps(meta)[:-1]+',"frames":[\n')
        for idx,line in enumerate(src):
            players = tracker.update(json.loads(line),idx)
            ids.update(p["id"] for p in players)
            record = json.dumps(dict(frame=idx,time=round(idx/fps,5),players=players),separators=(",",":"))
            out.write((",\n" if idx else "")+record)
            update(idx+1)
        out.write("\n]}")
    raw.unlink()
    save(tracks=len(ids))
    advance(3)
    if codec != "h264" or job["ext"] not in (".mp4",".mov"):
        sp.run(["ffmpeg","-y","-v","error",*INPUT_OPTIONS,"-i",str(path),"-map","0:v:0","-map","0:a:0?",
                "-vf","pad=ceil(iw/2)*2:ceil(ih/2)*2","-pix_fmt","yuv420p","-preset","veryfast",
                "-c:v","libx264","-c:a","aac","-movflags","+faststart",str(folder/"preview.mp4")],check=True)
        save(preview=True)

