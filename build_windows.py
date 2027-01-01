"""Build a portable x64 app in a fresh directory, outside the source tree."""
from importlib.metadata import distribution
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

NAME = "sticker-preflight"
DEPS = ["pypdf","openpyxl","et_xmlfile","defusedxml"]
ROOT = Path(__file__).resolve().parent


def build(dest):
    if sys.platform != "win32" or sys.maxsize < 2**32:
        raise SystemExit("Run this build on 64-bit Windows with 64-bit CPython.")
    dest.mkdir(parents=True, exist_ok=True)
    package = dest / NAME
    archive = dest / (NAME + "-windows-x64.zip")
    if archive.exists() or package.exists():
        raise SystemExit("Choose an empty output location.")
    with tempfile.TemporaryDirectory() as work:
        args = [sys.executable, "-m", "PyInstaller", "--clean", "--windowed",
                "--onedir", "--noupx", "--name", NAME, "--specpath", work,
                "--distpath", str(dest), "--workpath", work, "--log-level", "WARN"]
        if "numpy" not in DEPS:
            args.extend(["--exclude-module", "numpy"])
        subprocess.run(args + ["desktop.py"], cwd=ROOT, check=True)

    package_files(package, archive)


def package_files(package, archive):
    # Export only tracked fixtures, never a user's reports or extra photos.
    names = subprocess.check_output(["git", "ls-files", "-z", "--", "examples"], cwd=ROOT)
    for name in names.decode().split("\0"):
        if not name:
            continue
        path = ROOT / name
        if not path.resolve().is_relative_to(ROOT / "examples"):
            raise ValueError(f"Unexpected example {name}")
        (package / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, package / name)
    for name in ["README.md", "LICENSE", "WINDOWS-NOTICES.txt"]:
        shutil.copyfile(ROOT / name, package / name)
    licenses = package / "licenses"
    licenses.mkdir()
    prefix = Path(sys.base_prefix)
    shutil.copyfile(prefix / "LICENSE.txt", licenses / "Python.txt")
    for notice in (prefix / "tcl").glob("*/license.terms"):
        shutil.copyfile(notice, licenses / (notice.parent.name + ".txt"))
    manifest = []
    extra = ["pillow"] if (package / "_internal" / "PIL").is_dir() and "pillow" not in DEPS else []
    for name in [*DEPS, *extra, "pyinstaller"]:
        dist = distribution(name)
        manifest.append(f"{name} {dist.version} https://pypi.org/project/{name}/{dist.version}/")
        for entry in dist.files or []:
            if ".dist-info" in entry.parts[0] and any(word in entry.name.upper() for word in ("LICENSE", "COPYING", "NOTICE", "AUTHORS")):
                target = licenses / name / Path(*entry.parts[1:])
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(dist.locate_file(entry), target)
    (licenses / "packages.txt").write_text("\n".join(manifest) + "\n", encoding="utf-8")
    with ZipFile(archive, "x", ZIP_DEFLATED) as z:
        for path in sorted(package.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(package.parent))
    print(archive)


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "dist").resolve())
