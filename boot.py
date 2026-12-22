"""Abre o KZN Tools: busca a versão nova no GitHub, aplica e, se ela não abrir, volta para a anterior."""
import io, json, os, shutil, ssl, subprocess, sys, time, traceback, urllib.request, zipfile

REPO, BRANCH = "kauaaragao-tech/kzn-tools", "main"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/app/version.json"
ZIP_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}"

ROOT = os.environ.get("KZN_DATA") or os.path.dirname(os.path.abspath(__file__))
APP, NEW, OLD = (os.path.join(ROOT, n) for n in ("app", "app.nova", "app.anterior"))
BAD = os.path.join(ROOT, ".versao-com-erro")
STAMP = os.path.join(ROOT, ".atualizado")
WIN = os.name == "nt"
NOWIN = {"creationflags": 0x08000000} if WIN else {}


def fetch(url, timeout):
    try:
        import certifi
        ctx = ssl.create_default_context()
        ctx.load_verify_locations(certifi.where())
    except ImportError:
        ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": "KZN-Tools", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx if url.startswith("https") else None) as r:
        return r.read(50_000_000)


def key(v):
    return tuple(int(x) for x in str(v).split("."))


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def local_version():
    try:
        return json.loads(read(os.path.join(APP, "version.json")))["version"]
    except (ValueError, KeyError):
        return "0"


def newer(timeout=4):
    """Devolve o número da versão nova, ou None."""
    v = json.loads(fetch(VERSION_URL, timeout))["version"]
    return v if key(v) > key(local_version()) and v != read(BAD).strip() else None


def move(a, b):
    for n in range(10):  # no Windows o antivírus pode segurar o arquivo por um instante
        try:
            return os.rename(a, b)
        except PermissionError:
            if n == 9:
                raise
            time.sleep(.3)


def update():
    v = newer()
    if not v:
        return
    z = zipfile.ZipFile(io.BytesIO(fetch(ZIP_URL, 30)))
    shutil.rmtree(NEW, ignore_errors=True)
    for i in z.infolist():
        parts = i.filename.split("/")[1:]  # tira a pasta kzn-tools-main
        if i.is_dir() or len(parts) < 2 or parts[0] != "app" or ".." in parts or "\\" in i.filename:
            continue
        dst = os.path.join(NEW, *parts[1:])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(z.read(i))
    if json.loads(read(os.path.join(NEW, "version.json")))["version"] != v:
        return  # GitHub ainda está publicando; fica para a próxima
    compile(read(os.path.join(NEW, "server.py")), "server.py", "exec")
    if not os.path.isfile(os.path.join(NEW, "web", "index.html")):
        raise RuntimeError("versão incompleta")
    if read(os.path.join(NEW, "requirements.txt")) != read(os.path.join(APP, "requirements.txt")) \
            and os.path.exists(STAMP):
        os.remove(STAMP)  # o servidor instala os componentes novos ao abrir
    shutil.rmtree(OLD, ignore_errors=True)
    move(APP, OLD)
    try:
        move(NEW, APP)
    except OSError:
        move(OLD, APP)
        raise
    print("atualizado para", v)


def start():
    """True se abriu; False se caiu logo na largada."""
    p = subprocess.Popen([sys.executable, os.path.join(APP, "server.py"), *sys.argv[1:]], cwd=ROOT, **NOWIN)
    for _ in range(16):
        time.sleep(.5)
        if p.poll() is not None:
            return p.returncode in (0, -1, -2, -9, -15)  # fechado pelo sistema não é defeito
    return True


def main():
    if not os.path.isdir(APP) and os.path.isdir(OLD):
        move(OLD, APP)
    try:
        update()
    except Exception:  # sem internet ou GitHub fora: abre a versão que já tem
        traceback.print_exc()
    shutil.rmtree(NEW, ignore_errors=True)
    if not start() and os.path.isdir(OLD):
        with open(BAD, "w") as f:
            f.write(local_version())
        broken = os.path.join(ROOT, "app.quebrada")
        shutil.rmtree(broken, ignore_errors=True)
        move(APP, broken)
        move(OLD, APP)
        print("a versão nova não abriu; voltei para", local_version())
        start()


if __name__ == "__main__":
    if sys.stdout is None or WIN and "pythonw" in sys.executable.lower():
        sys.stdout = sys.stderr = open(os.path.join(ROOT, "boot.log"), "w", encoding="utf-8", buffering=1)
    main()
