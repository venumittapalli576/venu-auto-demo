"""Build the two files the AWS console setup needs, on any laptop (Windows, Mac, Linux).

    python real/make_upload_files.py

Needs: Python 3.10+ and internet. Makes real/upload/:
    card-images.zip        the 7 card pictures -> upload to the S3 bucket's cards/ folder
    rcs-sender-lambda.zip  sender code + current boto3 -> upload in the Lambda console (handler.lambda_handler)
VW press photos are downloaded from media.vw.com/assets/images/medium (public press site) and never committed.
"""
import json, shutil, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path

REAL = Path(__file__).resolve().parent
DOWNLOADS, UPLOAD = REAL / "downloads", REAL / "upload"


def step(msg):
    print(f"== {msg}", flush=True)


def pip(*args):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", *args], check=True)


def main():
    catalog = json.loads((REAL / "catalog.json").read_text(encoding="utf-8"))

    step("1/4 download VW press photos")
    DOWNLOADS.mkdir(exist_ok=True)
    names = [m["cut"] for m in catalog["models"].values()] + [catalog["wheels"]["photo"], catalog["hero_photo"]]
    for n in names:
        p = DOWNLOADS / n
        if not p.exists() or p.stat().st_size == 0:
            req = urllib.request.Request(f"https://media.vw.com/assets/images/medium/{n}",
                                         headers={"User-Agent": "Mozilla/5.0 (internal demo)"})
            p.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    print(f"   {len(names)} photos ready")

    step("2/4 render card images")
    try:
        import PIL  # noqa: F401
    except ImportError:
        pip("pillow")
    with tempfile.TemporaryDirectory() as tmp:
        cards = Path(tmp) / "cards"
        cards.mkdir()
        subprocess.run([sys.executable, "-I", str(REAL / "scripts" / "build_cards.py"), str(DOWNLOADS), str(cards)],
                       check=True, stdout=subprocess.DEVNULL)
        jpgs = sorted(f for f in cards.glob("*.jpg") if not f.name.startswith("_"))
        UPLOAD.mkdir(exist_ok=True)
        with zipfile.ZipFile(UPLOAD / "card-images.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in jpgs:
                z.write(f, f.name)
    print(f"   {len(jpgs)} cards: {', '.join(f.name for f in jpgs)}")

    step("3/4 package the sender Lambda (code + catalog + current boto3)")
    with tempfile.TemporaryDirectory() as tmp:
        pkg = Path(tmp)
        for f in (REAL / "lambda" / "handler.py", REAL / "lambda" / "rcs_cards.py", REAL / "catalog.json"):
            shutil.copy(f, pkg)
        pip("--target", str(pkg), "boto3")
        with zipfile.ZipFile(UPLOAD / "rcs-sender-lambda.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in pkg.rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    z.write(f, f.relative_to(pkg))

    step("4/4 done")
    for n in ("card-images.zip", "rcs-sender-lambda.zip"):
        p = UPLOAD / n
        print(f"   {p}  ({p.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
