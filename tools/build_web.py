"""Build the browser version for itch.io: python tools/build_web.py  ->  build/border-lines-web.zip

The zip holds everything (Python for WebAssembly, pygame and the game), so the page does not
depend on any other site. The runtime is the pygbag one; it is downloaded once and cached.
"""

import os
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
CACHE = os.path.join(BUILD, "runtime-cache")
OUT = os.path.join(BUILD, "border-lines-web.zip")

# Pinned commit of https://github.com/pygame-web/archives, so every build gives the same result
SOURCE = "https://raw.githubusercontent.com/pygame-web/archives/5ab484fcee674a99492cceb7bf3340239da63d7a/"
WHEEL = "cp312/pygame_static-1.0-cp312-cp312-wasm32_bi_emscripten.whl"
RUNTIME = {
    "0.9/pythons.js": "pythons.js",
    "0.9/browserfs.min.js": "browserfs.min.js",
    "0.9/empty.ogg": "empty.ogg",
    "0.9/cpython312/main.js": "cpython312/main.js",
    "0.9/cpython312/main.wasm": "cpython312/main.wasm",
    "0.9/cpython312/main.data": "cpython312/main.data",
    "repo/" + WHEEL: "repo/" + WHEEL,
}


def fetch(path: str) -> bytes:
    """Download a runtime file once and keep it in build/runtime-cache."""
    local = os.path.join(CACHE, *path.split("/"))
    if not os.path.isfile(local):
        print("downloading", path)
        os.makedirs(os.path.dirname(local), exist_ok=True)
        with urllib.request.urlopen(SOURCE + path) as r:
            data = r.read()
        with open(local, "wb") as f:
            f.write(data)
    with open(local, "rb") as f:
        return f.read()


def pack_game() -> str:
    """The game itself: main.py, game/ and data/ in a zip that is mounted as a folder."""
    apk = os.path.join(BUILD, "borderlines.apk")
    with zipfile.ZipFile(apk, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(ROOT, "main.py"), "assets/main.py")
        for top in ("game", "data"):
            for folder, dirs, files in os.walk(os.path.join(ROOT, top)):
                dirs[:] = sorted(d for d in dirs if d != "__pycache__")
                for name in sorted(files):
                    full = os.path.join(folder, name)
                    z.write(full, "assets/" + os.path.relpath(full, ROOT).replace(os.sep, "/"))
    return apk


def local_packages(startup: str) -> str:
    """Make the runtime take pygame from this zip instead of the pygbag site."""
    repos = "                await aio.pep0723.async_repos()\n"
    install = "            for dep in deps:\n                await aio.pep0723.pip_install(dep)\n"
    if startup.count(repos) != 1 or startup.count(install) != 1:
        raise SystemExit("the pygbag runtime has changed: update local_packages()")
    here = "str(platform.window.config.cdn) + 'repo/'"
    startup = startup.replace(repos, f"                Config.PKG_INDEXES = [{here}]\n" + repos)
    set_source = f"            for repo in Config.pkg_repolist:\n                repo['-CDN-'] = {here}\n"
    return startup.replace(install, set_source + install)


def main() -> None:
    os.makedirs(BUILD, exist_ok=True)
    apk = pack_game()
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("index.html", "favicon.png", "loading.jpg", "logo.png"):
            z.write(os.path.join(ROOT, "web", name), name)
        z.write(apk, "borderlines.apk")
        for src, dst in RUNTIME.items():
            z.writestr("runtime/" + dst, fetch(src))
        z.writestr("runtime/cpythonrc.py", local_packages(fetch("0.9/cpythonrc.py").decode("utf-8")))
        z.writestr("runtime/repo/index-090-cp312.json", '{"-CDN-": "", "pygame.base": "%s"}' % WHEEL)
        z.writestr("runtime/repo/repodata.json", '{"packages": {}}')
    print(f"done: {OUT} ({os.path.getsize(OUT) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
