"""PitchTrack. A single local worker serializes jobs to bound CPU and RAM use."""
import json
import shutil
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import RLock, Timer

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent
JOBS = ROOT / "data"
JOBS.mkdir(exist_ok=True)
WEB = ROOT / "pitchtrack" / "dist"
PORT = 8765
ORIGINS = {f"http://{hostname}:{PORT}" for hostname in ("localhost", "127.0.0.1")}
MAX_SIZE = 2 * 1024**3
pool = ThreadPoolExecutor(max_workers=1)
lock = RLock()
jobs = {}
app = FastAPI(title="PitchTrack", version="6.0", redoc_url=None, docs_url=None)
v5_status = {}
v6_status = {}
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


def save(key, **values):
    with lock:
        job = jobs[key]
        job.update(values)
        if values.keys() == {"current", "progress"}:
            return
        folder = JOBS / key
        tmp = folder / "state.tmp"
        tmp.write_text(json.dumps(job), encoding="utf-8")
        for attempt in range(8):
            try:
                tmp.replace(folder / "state.json")
                break
            except PermissionError:
                if attempt == 7:
                    raise
                time.sleep(.05)


for state in JOBS.glob("*/state.json"):
    info = json.loads(state.read_text(encoding="utf-8"))
    jobs[info["id"]] = info
    report = state.parent / 'v5' / 'report.json'
    if report.exists():
        v5_status[info['id']] = json.loads(report.read_text(encoding='utf-8'))
    if info["status"] in ("running", "queued"):
        save(info["id"], status="error", error="Server berhenti sebelum proses selesai. Ulangi proses.")


@app.middleware("http")
async def local_only(request: Request, call_next):
    if (request.headers.get("origin") not in (None, *ORIGINS)
            or request.headers.get("sec-fetch-site") == "cross-site"
            or (request.method not in {"GET", "HEAD"} and request.headers.get("X-PitchTrack") != "1")):
        return JSONResponse({"detail": "Akses hanya dari dashboard lokal."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif request.url.path == "/" or request.url.path.endswith((".html", ".css", ".js", ".svg")):
        # Revalidate the dashboard on reload while retaining the local media cache.
        response.headers["Cache-Control"] = "no-cache"
    return response


def process(key):
    import logging
    try:
        save(key, status="running", stage=1)
        from pipeline import analyze
        job = jobs[key]
        analyze(JOBS / key, job, lambda **changes: save(key, **changes))
        with lock:
            save(key, status="done", progress=100, stage=4)
            start_v5(key)
    except Exception as exc:
        logging.exception("Gagal memproses %s", key)
        message = str(exc) if isinstance(exc, ValueError) else "Proses gagal. Periksa terminal Python, model, FFmpeg, dan ruang disk."
        save(key, status="error", error=message)


def public_job(job):
    """Present one pipeline and never promote an intermediate asset to final output."""
    key=job['id']
    field=v5_status.get(key,{})
    identity=v6_status.get(key,{}) if field.get('state')=='done' else {}
    result=dict(available=identity.get('state')=='done',rendered=bool(identity.get('rendered')),
                revision=identity.get('revision'),busy=bool(identity.get('busy')),
                anchors=field.get('anchors',0),automatic=bool(field.get('automatic')),
                stale=bool(field.get('stale')),step='',action=None)
    view=dict(job,result=result)
    if job['status']!='done':
        return view
    for name in ['videoSize','jsonSize','tracks']:
        view.pop(name,None)
    view.update(current=0,times=job['times'][:3],stage=3,progress=70,status='running')
    if field.get('state')=='running':
        result.update(step=field['step'],busy=True)
        view['progress']+=min(9,field['progress']*10//58)
        return view
    if field.get('state')!='done':
        view.update(status='error' if field.get('error') else 'pending',
                    error=field.get('error') or 'Lanjutkan analisis untuk menyiapkan hasil akhir.')
        result['action']='refine'
        return view
    view['progress']=80
    if result['available']:
        result.update(lineup=identity.get('lineup',False),review=identity.get('review',0))
        view.update(tracks=identity['total'],stage=4,progress=90)
        output=registry_path(key)
        view['jsonSize']=(output/'tracking.json').stat().st_size
    if result['busy']:
        result['step']=identity['step']
        view['progress']+=min(9,identity['progress']//10)
    elif result['rendered']:
        view.update(status='done',stage=5,progress=100,videoSize=(output/'tracking.mp4').stat().st_size)
    else:
        view.update(status='error' if identity.get('error') else 'pending',
                    error=identity.get('error') or ('Perubahan tersimpan. Render ulang untuk memperbarui video.'
                              if result['available'] else 'Lanjutkan pencocokan pemain untuk menyiapkan hasil akhir.'))
        result['action']='identity'
    if field.get('error'):
        result['warning']=field['error']
    return view


@app.get("/api/jobs")
def history():
    with lock:
        return [public_job(j) for j in sorted(jobs.values(), key=lambda j: -j["created"])]


@app.post("/api/jobs", status_code=202)
async def upload(request: Request, name: str):
    name = name.replace(chr(92), "/").split("/")[-1]
    ext = Path(name).suffix.lower()
    if ext not in (".mp4", ".mov", ".avi", ".mkv", ".webm") or len(name) > 255:
        raise HTTPException(400, "Pilih video MP4, MOV, AVI, MKV, atau WebM.")
    key = uuid.uuid4().hex
    folder = JOBS / key
    folder.mkdir()
    start = time.monotonic()
    size = 0
    try:
        with (folder / ("input" + ext)).open("wb") as out:
            async for part in request.stream():
                size += len(part)
                if size > MAX_SIZE:
                    raise HTTPException(413, "Ukuran video melebihi 2 GB.")
                out.write(part)
        if size == 0:
            raise HTTPException(400, "File kosong.")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    with lock:
        jobs[key] = dict(id=key, name=name, ext=ext, size=size, created=time.time(),
                         status="queued", stage=1, times=[time.monotonic()-start], progress=5)
        save(key)
        result = jobs[key].copy()
    pool.submit(process, key)
    return result


def find(key):
    if key not in jobs:
        raise HTTPException(404, "Video tidak ditemukan.")
    return jobs[key]


@app.post("/api/jobs/{key}/retry", status_code=202)
def retry(key: str):
    with lock:
        job = find(key)
        if job["status"] != "error":
            raise HTTPException(409, "Video tidak dapat diproses ulang saat ini.")
        save(key, status="queued", error=None, stage=1, progress=5, current=0, times=job["times"][:1])
        pool.submit(process, key)
        return job.copy()


@app.delete("/api/jobs/{key}")
def delete(key: str):
    with lock:
        check_v5(key)
        if camera_status.get(key,{}).get("state") == "running":
            raise HTTPException(409, "Tunggu hingga analisis kamera selesai.")
        if find(key)["status"] not in ("done", "error"):
            raise HTTPException(409, "Tunggu hingga proses selesai.")
        try:
            shutil.rmtree(JOBS / key)
        except OSError:
            raise HTTPException(409, "Tutup pemutar video lalu coba lagi.")
        del jobs[key]
        camera_status.pop(key, None)
        v5_status.pop(key, None)
        v6_status.pop(key, None)
    return {"ok": True}


@app.get("/api/jobs/{key}/{asset}")
def media(key: str, asset: str, download: bool = False, rev: str = ''):
    with lock:
        job=find(key)
        files = {"original": "input"+job["ext"], "poster": "poster.jpg", "preview": "preview.mp4"}
        base=JOBS/key
        # Previously shared links resolve to the same current result.
        if asset in ('video5','video6','cover5','cover6','json5','json6'):
            asset=asset[:-1]
        if asset in ('video','cover','json'):
            status=v6_status.get(key,{})
            if job['status']!='done' or status.get('state')!='done':
                raise HTTPException(404,'Hasil akhir belum tersedia.')
            if rev and rev!=status['revision']:
                raise HTTPException(409,'Hasil telah diperbarui. Muat ulang halaman.')
            base=registry_path(key)
            files={'json':'tracking.json'}
            if status.get('rendered'):
                files.update(video='tracking.mp4',cover='cover.jpg')
        if asset not in files or not (path := base/files[asset]).is_file():
            raise HTTPException(404, "Berkas belum tersedia.")
    filename = Path(job["name"]).stem + "-tracking" + path.suffix if download else None
    return FileResponse(path, filename=filename, media_type="video/mp4" if asset=="preview" else None)


camera_status = {}
camera_pool = ThreadPoolExecutor(max_workers=1)


def check_v5(key):
    check_v6(key)
    if v5_status.get(key,{}).get('state')=='running':
        raise HTTPException(409, "Tunggu hingga pemetaan lapangan selesai.")


def mark_stale(key):
    if v5_status.get(key,{}).get('state')=='done':
        import pitch
        v5_status[key]=dict(v5_status[key],stale=True)
        pitch.write_json(JOBS/key/'v5/report.json',v5_status[key])


def run_v5(key, job):
    import logging
    import pitch
    folder=JOBS/key
    target=folder/'v5'
    previous=target/'report.json'
    def progress(step,value):
        v5_status[key]=dict(state='running',step=step,progress=value)
    try:
        import refine
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(dir=folder,prefix='work-v5-') as tmp:
            output=Path(tmp)
            summary,config,camera=refine.run(folder,job,progress,output)
            report=dict(state='done',revision=uuid.uuid4().hex,unified=True,**summary)
            pitch.write_json(output/'report.json',report)
            with lock:
                if camera and not (folder/'camera.json').exists():
                    pitch.write_json(folder/'camera.json',camera)
                if config.get('automatic'):
                    pitch.write_json(folder/'calibration.json',config)
                # Switch the complete set together, keeping earlier output on failure.
                old=output/'old'
                if target.exists():
                    target.rename(old)
                try:
                    (output/'ready').mkdir()
                    for name in ['fragments.cache','report.json']:
                        (output/name).rename(output/'ready'/name)
                    (output/'ready').rename(target)
                except Exception:
                    if old.exists():
                        old.rename(target)
                    raise
                v5_status[key]=report
                v6_status.pop(key,None)
                start_identity(key)
    except Exception as exc:
        logging.exception('Analisis V5 gagal')
        reason=str(exc) if isinstance(exc,ValueError) else 'Analisis lapangan gagal. Periksa terminal dan ruang disk.'
        status=json.loads(previous.read_text(encoding='utf-8')) if previous.exists() else {'state':'error'}
        v5_status[key]=dict(status,error=reason)


@app.post('/api/jobs/{key}/refine',status_code=202)
def start_v5(key: str):
    with lock:
        job=find(key)
        if job['status']!='done' or camera_status.get(key,{}).get('state')=='running':
            raise HTTPException(409,'Tunggu hingga tracking dan koreksi kamera selesai.')
        check_v5(key)
        v5_status[key]=dict(state='running',progress=0,step='Menunggu antrean lokal')
        pool.submit(run_v5,key,job.copy())
        return v5_status[key]


def pitch_job(key):
    if key == "sample":
        return json.loads((WEB / "sample/state.json").read_text(encoding="utf-8"))
    job = find(key)
    if job["status"] != "done":
        raise HTTPException(409, "Tunggu hingga tracking selesai.")
    return job


def pitch_path(key, name):
    path = JOBS / key / name
    if key == "sample" and not path.exists():
        return WEB / "sample" / name
    return path


@app.get("/api/pitch/{key}")
def read_pitch(key: str):
    pitch_job(key)
    path = pitch_path(key, "calibration.json")
    config = json.loads(path.read_text()) if path.exists() else dict(
        length=105, width=68, anchors=[], useCamera=False)
    camera = pitch_path(key, "camera.json")
    config["camera"] = json.loads(camera.read_text()) if camera.exists() else []
    config["status"] = camera_status.get(key, {"state":"idle"})
    return config


@app.post("/api/pitch/{key}")
def save_pitch(key: str, config: dict):
    import pitch
    job = pitch_job(key)
    try:
        validated = pitch.validate(config, job)
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        raise HTTPException(422, str(exc) if isinstance(exc,ValueError) else "Data kalibrasi tidak valid.")
    with lock:
        pitch_job(key)
        check_v5(key)
        pitch.write_json(JOBS / key / "calibration.json", validated)
        mark_stale(key)
    return validated


def run_camera(key, job):
    import logging
    import pitch
    folder = WEB / "sample" if key == "sample" else JOBS / key
    source = folder / ("original.mp4" if key == "sample" else "input"+job["ext"])
    def progress(value):
        camera_status[key] = dict(state="running", progress=value)
    try:
        from refine import observations_path
        samples = pitch.estimate_camera(source, observations_path(folder), progress)
        pitch.write_json(JOBS/key/"camera.json", samples)
        camera_status[key] = dict(state="done", progress=100)
    except Exception as exc:
        logging.exception("Analisis kamera gagal")
        msg = str(exc) if isinstance(exc,ValueError) else "Periksa instalasi OpenCV dan FFmpeg di terminal."
        camera_status[key] = dict(state="error", error=msg)


@app.post("/api/pitch/{key}/camera", status_code=202)
def start_camera(key: str):
    with lock:
        check_v5(key)
        job = pitch_job(key)
        if camera_status.get(key,{}).get("state") != "running":
            camera_status[key] = dict(state="running", progress=0)
            mark_stale(key)
            camera_pool.submit(run_camera, key, job.copy())
        return camera_status[key]


@app.get("/api/pitch/{key}/camera")
def get_camera_status(key: str):
    pitch_job(key)
    return camera_status.get(key, {"state":"idle"})


def registry_path(key):
    find(key)
    status=v5_status.get(key,{})
    if status.get('state')!='done':
        raise HTTPException(409,'Tunggu hingga pemetaan lapangan selesai.')
    return JOBS/key/('hasil' if status.get('unified') else 'v6')/status['revision']


def check_v6(key):
    if v6_status.get(key,{}).get('busy'):
        raise HTTPException(409,'Tunggu hingga pemrosesan selesai.')


def registry_state(key,reg):
    marker=registry_path(key)/'render.json'
    rendered=(marker.exists() and json.loads(marker.read_text())['revision']==reg['revision']
              and (marker.parent/'tracking.mp4').is_file() and (marker.parent/'cover.jpg').is_file())
    return dict(state='done',revision=reg['revision'],rendered=rendered,
                lineup=bool(reg.get('lineup')),review=reg.get('stats',{}).get('review',0),
                total=reg.get('stats',{}).get('slots',len(reg['players'])),count=len(reg['fragments']))


for key,report in v5_status.items():
    stored=registry_path(key)/'registry.json'
    if stored.exists():
        v6_status[key]=registry_state(key,json.loads(stored.read_text(encoding='utf-8')))


def run_identity(key,job):
    import logging
    def progress(step,value):
        v6_status[key]=dict(v6_status[key],busy=True,step=step,progress=value)
    try:
        import identity
        folder=JOBS/key
        out=registry_path(key)
        out.mkdir(exist_ok=True,parents=True)
        saved=out/'registry.json'
        if saved.exists():
            reg=identity.read(saved)
        else:
            reg=identity.build(folder,job,out,progress)
            identity.publish(folder,out,reg)
        v6_status[key]=dict(registry_state(key,reg),busy=True,step='Menyiapkan video',progress=0)
        identity.render_video(folder,out,job,reg,progress)
        v6_status[key]=registry_state(key,reg)
    except Exception as exc:
        logging.exception('Proses V6 gagal')
        msg=str(exc) if isinstance(exc,ValueError) else 'Pencocokan atau render gagal. Periksa terminal lokal.'
        current=v6_status[key]
        if current.get('state')!='done':
            current={'state':'error'}
        v6_status[key]=dict(current,busy=False,error=msg)


@app.post('/api/players/{key}/run',status_code=202)
def start_identity(key: str):
    with lock:
        registry_path(key)
        check_v5(key)
        if camera_status.get(key,{}).get('state')=='running':
            raise HTTPException(409,'Tunggu sampai koreksi kamera selesai.')
        status=v6_status.get(key,{})
        if status.get('rendered'):
            return status
        if status.get('state')!='done':
            status={'state':'running'}
        v6_status[key]=dict(status,busy=True,step='Antrean lokal',progress=0)
        pool.submit(run_identity,key,jobs[key].copy())
        return v6_status[key]


@app.get('/api/players/{key}')
def registry(key: str):
    with lock:
        path=registry_path(key)/'registry.json'
        if not path.is_file():
            raise HTTPException(404,'Registri pemain belum siap.')
        data=json.loads(path.read_text(encoding='utf-8'))
        data['canUndo']=bool(data.pop('history'))
        return data


@app.get('/api/players/{key}/photo/{member}')
def photo(key: str,member: int):
    path=registry_path(key)/f'{member}.jpg'
    if not path.is_file():
        raise HTTPException(404,'Foto tidak tersedia.')
    return FileResponse(path)


@app.get('/api/players/{key}/fragment/{member}')
def fragment(key: str,member: int,rev: str):
    """Boxes for the registry's local clip player, without another rendered MP4."""
    from refine import rows
    with lock:
        path=registry_path(key)/'tracking.json'
        if rev!=v6_status.get(key,{}).get('revision'):
            raise HTTPException(409,'Registri berubah. Muat ulang halaman.')
    boxes={}
    for row in rows(path):
        for p in row['players']+row.get('unassigned',[]):
            if p.get('fragmentId',p.get('v5Id'))==member:
                boxes[row['frame']]=p['bbox']
                break
    if not boxes:
        raise HTTPException(404,'Lintasan tidak ditemukan.')
    return boxes


@app.post('/api/players/{key}')
def change_identity(key: str, action: dict):
    import identity
    with lock:
        out=registry_path(key)
        check_v6(key)
        path=out/'registry.json'
        if not path.exists():
            raise HTTPException(404,'Registri pemain belum siap.')
        old=identity.read(path)
        if action.get('revision')!=old['revision']:
            raise HTTPException(409,'Registri sudah berubah. Muat ulang sebelum menyimpan.')
        try:
            reg=identity.edit(old,action)
        except ValueError as exc:
            raise HTTPException(422,str(exc))
        identity.publish(JOBS/key,out,reg)
        v6_status[key]=registry_state(key,reg)
        return registry(key)


app.mount("/", StaticFiles(directory=WEB, html=True))
if __name__ == "__main__":
    import uvicorn
    if "--open" in sys.argv:
        import webbrowser
        Timer(1.5, webbrowser.open, args=(f"http://127.0.0.1:{PORT}/",)).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, access_log=False)
