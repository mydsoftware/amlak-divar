# -*- coding: utf-8 -*-
"""پشتیبان‌گیری امن، بازیابی و انتقال داده‌های برنامه."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, sqlite3, sys, tempfile, zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
BACKUP_DIR = ROOT / "data" / "backup"
ALLOWED = {"data/amlak.sqlite3","data/automation.sqlite3","agent divar/data/leads.sqlite3","config.json","data/progress.json","data/dezful_osm_index.json","data/neighborhoods_dezful.geojson"}
MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024

def _hash(path: Path) -> str:
    digest=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b""): digest.update(chunk)
    return digest.hexdigest()

def create_backup(destination: str | Path | None = None) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target=Path(destination) if destination else BACKUP_DIR/f"amlak-backup-{datetime.now():%Y%m%d-%H%M%S}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    manifest={"format":1,"created_at":datetime.now().astimezone().isoformat(),"files":{}}
    with tempfile.TemporaryDirectory() as temp:
        staging=Path(temp)
        for rel in sorted(ALLOWED):
            source=ROOT/rel
            if not source.is_file(): continue
            staged=staging/rel; staged.parent.mkdir(parents=True,exist_ok=True)
            if source.suffix==".sqlite3":
                src=sqlite3.connect(source); dst=sqlite3.connect(staged)
                try: src.backup(dst)
                finally: dst.close(); src.close()
                check=sqlite3.connect(staged)
                try:
                    if check.execute("PRAGMA integrity_check").fetchone()[0]!="ok": raise RuntimeError(f"بانک اطلاعاتی سالم نیست: {rel}")
                finally: check.close()
            else: shutil.copy2(source,staged)
            manifest["files"][rel]={"sha256":_hash(staged),"size":staged.stat().st_size}
        (staging/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
        with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for file in staging.rglob("*"):
                if file.is_file(): archive.write(file,file.relative_to(staging).as_posix())
    return target

def restore_backup(archive_path: str | Path) -> list[str]:
    archive_path=Path(archive_path)
    if not archive_path.is_file(): raise FileNotFoundError(archive_path)
    with zipfile.ZipFile(archive_path) as archive:
        infos=archive.infolist()
        if sum(x.file_size for x in infos)>MAX_ARCHIVE_BYTES: raise ValueError("حجم فایل پشتیبان از حد مجاز بیشتر است.")
        names=set()
        for info in infos:
            p=PurePosixPath(info.filename)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError("مسیر ناامن در فایل پشتیبان شناسایی شد.")
            names.add(info.filename)
        if "manifest.json" not in names: raise ValueError("فایل manifest در بسته وجود ندارد.")
        manifest=json.loads(archive.read("manifest.json"))
        if manifest.get("format")!=1 or not isinstance(manifest.get("files"),dict): raise ValueError("ساختار بسته معتبر نیست.")
        entries=manifest["files"]
        if not set(entries).issubset(ALLOWED): raise ValueError("بسته شامل مسیرهای پشتیبانی‌نشده است.")
        for rel,metadata in entries.items():
            if rel not in names or hashlib.sha256(archive.read(rel)).hexdigest()!=metadata.get("sha256"):
                raise ValueError(f"اعتبارسنجی فایل {rel} ناموفق بود.")
        create_backup()
        restored=[]
        with tempfile.TemporaryDirectory() as temp:
            staging=Path(temp)
            for rel in entries:
                target=staging/rel; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(archive.read(rel))
                if target.suffix==".sqlite3":
                    con=sqlite3.connect(target)
                    try:
                        if con.execute("PRAGMA integrity_check").fetchone()[0]!="ok": raise ValueError(f"بانک {rel} خراب است.")
                    finally: con.close()
            for rel in entries:
                target=ROOT/rel; target.parent.mkdir(parents=True,exist_ok=True)
                temporary=target.with_suffix(target.suffix+".restore-tmp")
                shutil.copy2(staging/rel,temporary); os.replace(temporary,target); restored.append(rel)
    return restored

def main():
    parser=argparse.ArgumentParser(description="پشتیبان‌گیری و انتقال داده‌های املاک")
    sub=parser.add_subparsers(dest="cmd",required=True)
    create=sub.add_parser("backup"); create.add_argument("--output")
    restore=sub.add_parser("restore"); restore.add_argument("archive")
    args=parser.parse_args()
    if args.cmd=="backup": print(create_backup(args.output))
    else: print("\\n".join(restore_backup(args.archive)))
if __name__=="__main__": main()
