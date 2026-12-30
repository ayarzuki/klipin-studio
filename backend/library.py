"""Personal media library; only known local managed paths are downloadable/deletable."""
from pathlib import Path
import os
import re
import shutil
import tempfile
import time
from uuid import uuid4
from fastapi import HTTPException
from .jobs import read_json, atomic_json, ID


def srt_stamp(seconds):
    ms = max(0, round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def make_srt(clip):
    entries = []
    for cue in sorted(clip.captions, key=lambda c: (c.start, c.end)):
        start, end = max(clip.start, cue.start), min(clip.end, cue.end)
        if end <= start or not cue.text.strip():
            continue
        # At a clipped boundary, prefer timed words if they are available.
        text = cue.text.strip()
        if cue.words and (cue.start < clip.start or cue.end > clip.end):
            text = " ".join(w.word.strip() for w in cue.words if w.end > start and w.start < end).strip()
        if text:
            entries.append(f"{len(entries)+1}\n{srt_stamp(start-clip.start)} --> {srt_stamp(end-clip.start)}\n{text}")
    return "\n\n".join(entries) + ("\n" if entries else "")


def clip_delivery(clip, metadata, name, index):
    from .advanced import grounded_cues
    captions = [c.model_dump() for c in clip.captions]
    excerpt = grounded_cues(captions,clip.start,clip.end)
    caption = " ".join(c["text"].strip() for c in excerpt)[:500]
    grounded = caption
    if not clip.groundedDelivery:
        # Preserve manual export behavior while separating fully contained text.
        legacy=[]
        for cue in sorted(clip.captions,key=lambda c:c.start):
            if cue.start<clip.end and cue.end>clip.start:
                text=cue.text.strip()
                if cue.words and (cue.start<clip.start or cue.end>clip.end):
                    text=" ".join(w.word.strip() for w in cue.words if w.end>clip.start and w.start<clip.end)
                if text:legacy.append(text)
        caption=" ".join(legacy)[:500]
    title = clip.clipName.strip() or clip.title.strip() or f"Klip {index:02d} · {Path(metadata['name']).stem}"
    return {"index":index,"filename":name+".mp4","title":title,"caption":caption,
            "caption_source":("transcript_excerpt" if caption==grounded else "overlapping_cue_excerpt") if caption else "none","grounded_description":grounded,"start":clip.start,"end":clip.end,
            "aspect":clip.aspect,"profile":clip.renderProfile,"zoom":clip.zoom}


def folder_size(path):
    total=0
    for root, dirs, files in os.walk(path, followlinks=False):
        for filename in files:
            try:
                p=Path(root)/filename
                if not p.is_symlink():
                    total+=p.stat().st_size
            except OSError:
                pass
    return total


class PersonalLibrary:
    def __init__(self, runtime, manager):
        self.runtime=runtime
        self.manager=manager
        self.projects=runtime/"projects"
        self.exports=runtime/"exports"
        self.media=runtime/"media"
        self.projects.mkdir(exist_ok=True)

    def preferences(self):
        return read_json(self.runtime/"preferences.json", {"export_directory":""})

    def set_preferences(self, directory):
        if directory:
            path=Path(directory).expanduser()
            if not path.is_absolute() or not path.is_dir():
                raise HTTPException(400,"Gunakan path absolut folder yang sudah ada di komputer.")
            path=path.resolve()
            try:
                with tempfile.TemporaryFile(dir=path):
                    pass
            except OSError:
                raise HTTPException(400,"Folder tidak dapat ditulisi.")
            directory=str(path)
        value={"export_directory":directory}
        atomic_json(self.runtime/"preferences.json",value)
        return value

    def copy_output(self,path,job_id):
        directory=self.preferences().get("export_directory")
        if not directory:
            return None
        dest=Path(directory)
        if dest.resolve()==path.parent.resolve():
            return str(path)
        target=dest/f"klipin-{job_id}{path.suffix}"
        if target.exists() and target.is_file() and not target.is_symlink():
            # Existing name is never overwritten (including changed user files).
            target=dest/f"klipin-{job_id}-{uuid4().hex[:6]}{path.suffix}"
        # Stage on same volume; publish complete copy non-destructively.
        tmp=dest/("."+uuid4().hex+".partial")
        try:
            with tmp.open("xb") as f, path.open("rb") as src:
                shutil.copyfileobj(src,f,1024*1024)
                f.flush()
                os.fsync(f.fileno())
            try:
                os.link(tmp,target)
            except OSError:
                # FAT/exFAT and some Windows folders lack hardlinks.
                with target.open("xb") as dst, tmp.open("rb") as src:
                    try:
                        shutil.copyfileobj(src,dst,1024*1024)
                        dst.flush()
                        os.fsync(dst.fileno())
                    except BaseException:
                        dst.close()
                        target.unlink(missing_ok=True)
                        raise
            return str(target)
        finally:
            tmp.unlink(missing_ok=True)

    def output(self, job_id):
        record=self.manager.get(job_id)
        if record["status"]!="done" or record.get("output_deleted"):
            raise HTTPException(404,"Hasil tidak ditemukan.")
        result=record["result"] or {}
        export=result.get("export") if record["kind"]=="auto" else result
        if not export or export.get("filename") not in (job_id+".mp4",job_id+".zip"):
            raise HTTPException(404,"Pekerjaan ini tidak memiliki ekspor.")
        path=self.exports/export["filename"]
        if not path.is_file():
            raise HTTPException(404,"File ekspor sudah tidak tersedia.")
        return path,export,record

    def list_outputs(self):
        outputs=[]
        for rec in self.manager.list():
            if rec["status"]!="done" or rec["kind"] not in ("auto","batch","render") or rec.get("output_deleted"):
                continue
            try: path,export,record=self.output(rec["id"])
            except HTTPException: continue
            outputs.append({"id":rec["id"],"source":rec["label"],"created_at":rec["created_at"],"kind":rec["kind"],
                            "size_bytes":path.stat().st_size,"url":export["url"],"filename":path.name,
                            "items":export.get("items",[]),"count":export.get("count",1),
                            "copy_path":rec.get("copy_path") or export.get("copy_path"),"copy_warning":export.get("copy_warning")})
        # v0.6 legacy output files without job journal are still accessible directly.
        return outputs

    def list_sources(self):
        return sorted((x for p in self.media.glob("*.json") if ID.fullmatch(p.stem)
                       and (self.media/(p.stem+".media")).is_file() and isinstance(x:=read_json(p),dict)),
                      key=lambda x:x.get("name","").casefold())

    def save_project(self, media_id, project):
        pid=str(project.get("id",""))
        if not re.fullmatch(r"[a-f0-9-]{32,36}",pid):
            raise HTTPException(400,"ID proyek tidak valid.")
        if not isinstance(project.get("name"),str) or len(project["name"])>200:
            raise HTTPException(400,"Nama proyek tidak valid.")
        value={"id":pid,"media_id":media_id,"updated_at":time.time(),"name":project["name"],"project":project}
        atomic_json(self.projects/(pid+".json"),value)
        return {k:v for k,v in value.items() if k!="project"}

    def get_project(self,pid):
        if not re.fullmatch(r"[a-f0-9-]{32,36}",pid):
            raise HTTPException(404,"Proyek tidak ditemukan.")
        result=read_json(self.projects/(pid+".json"))
        if not result:
            raise HTTPException(404,"Proyek tidak ditemukan.")
        return result

    def list_projects(self):
        rows=[]
        for path in self.projects.glob("*.json"):
            value=read_json(path)
            if isinstance(value,dict):
                rows.append({k:v for k,v in value.items() if k!="project"})
        return sorted(rows,key=lambda x:x["updated_at"],reverse=True)

    def storage(self):
        usage={k:folder_size(self.runtime/k) for k in ("media","exports","jobs","projects","models","ai-control")}
        disk=shutil.disk_usage(self.runtime)
        return {"runtime":str(self.runtime),"managed_bytes":sum(usage.values()),"breakdown":usage,"free_bytes":disk.free}

    def delete_output(self,job_id):
        with self.manager.lock:
            path,_,_=self.output(job_id)
            path.unlink()
            shutil.rmtree(self.manager.folder(job_id)/"clips",ignore_errors=True)
            self.manager._set(job_id,output_deleted=True)
