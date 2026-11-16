#!/usr/bin/env python3
"""Static pre-upload check of a `docker save` archive, emulating the ZAIC portal.

Why: on Sun 15/11/2026 the portal rejected S1 (md5 d9be8e28...) with
"/code/predict.sh not found in the image (current CMD: ['bash', '/code/predict.sh'])".
The image ran fine under `docker run`, because there /code was a symlink
(`ln -s /opt/lifemate /code`) that the container resolves. The portal inspects the
image filesystem statically (layer tars / extracted rootfs); an absolute symlink does
not resolve there, so no regular file `code/predict.sh` exists. `docker run` checks
cannot catch this; only a static check of the layers can.

This script reads the archive once as a stream (no extraction, no second copy on disk),
rebuilds the final filesystem view from the layers in manifest order (whiteouts and
opaque dirs applied) and checks:
  1. config: linux/amd64, Entrypoint empty, Cmd == expected (default bash /code/predict.sh);
  2. `code` is a real directory (not a symlink) and the Cmd script is a regular non-empty
     file reached without passing through any symlink;
  3. required files are regular files: predict.sh, predict_notebook.ipynb,
     start_jupyter.sh, training_code/README.md (all under /code);
  4. no absolute symlink anywhere under /code; relative symlinks leaving /code are errors;
  5. every `/code/...` path named in predict.sh / start_jupyter.sh exists as a regular
     file or directory without symlinks.

Usage:
  python3 -I check_portal_tar.py zac2026_X.tar.gz [--json report.json]
  docker save IMAGE | python3 -I check_portal_tar.py -        # before export, no disk
Exit code 0 = PASS, 1 = FAIL, 2 = could not read the archive.
"""
import argparse
import io
import json
import re
import sys
import tarfile
import time

REQUIRED = [
    "code/predict.sh",
    "code/predict_notebook.ipynb",
    "code/start_jupyter.sh",
    "code/training_code/README.md",
]
CAPTURE = {"code/predict.sh", "code/start_jupyter.sh"}
SMALL = 4_000_000


def norm(name):
    name = name.replace("\\", "/")
    while name.startswith("./"):
        name = name[2:]
    return name.strip("/")


def kind(m):
    if m.issym():
        return "symlink"
    if m.islnk():
        return "hardlink"
    if m.isdir():
        return "dir"
    if m.isreg():
        return "file"
    return "other"


def scan(stream_path):
    """Return (small_json_blobs, layer_entries, captured_text)."""
    small, layers, captured = {}, {}, {}
    if stream_path == "-":
        outer = tarfile.open(fileobj=sys.stdin.buffer, mode="r|*")
    else:
        outer = tarfile.open(stream_path, mode="r|*")
    for m in outer:
        if not m.isfile():
            continue
        name = norm(m.name)
        f = outer.extractfile(m)
        if m.size < SMALL:
            data = f.read()
            try:
                small[name] = json.loads(data)
                continue
            except Exception:
                pass
            f = io.BytesIO(data)
        try:
            inner = tarfile.open(fileobj=f, mode="r|*")
            entries = []
            for im in inner:
                p = norm(im.name)
                entries.append((p, kind(im), im.linkname, im.size))
                if p in CAPTURE and im.isreg() and im.size < SMALL:
                    captured.setdefault(name, {})[p] = inner.extractfile(im).read().decode("utf-8", "replace")
            layers[name] = entries
        except tarfile.ReadError:
            pass  # not a layer (attestation, config already parsed, etc.)
    return small, layers, captured


def pick_manifest(small):
    if "manifest.json" in small and isinstance(small["manifest.json"], list):
        man = small["manifest.json"]
        if len(man) != 1:
            return None, None, f"manifest.json has {len(man)} images (portal expects one)"
        man = man[0]
        return norm(man["Config"]), [norm(x) for x in man["Layers"]], None
    idx = small.get("index.json")
    if not idx:
        return None, None, "no manifest.json and no index.json"

    def blob(d):
        return "blobs/" + d.replace(":", "/")

    for desc in idx.get("manifests", []):
        obj = small.get(blob(desc["digest"]))
        if not obj:
            continue
        if "manifests" in obj:  # manifest list -> first real platform manifest
            for sub in obj["manifests"]:
                plat = sub.get("platform", {})
                if plat.get("os") == "linux" and plat.get("architecture") == "amd64":
                    obj = small.get(blob(sub["digest"]))
                    break
        if obj and "layers" in obj:
            return blob(obj["config"]["digest"]), [blob(x["digest"]) for x in obj["layers"]], None
    return None, None, "could not resolve an image manifest from index.json"


def build_fs(layer_order, layers):
    fs = {}
    missing = [l for l in layer_order if l not in layers]
    for lname in layer_order:
        for p, k, link, size in layers.get(lname, []):
            base = p.rsplit("/", 1)
            d, leaf = (base[0], base[1]) if len(base) == 2 else ("", base[0])
            if leaf == ".wh..wh..opq":
                pre = d + "/"
                for key in [x for x in fs if x.startswith(pre)]:
                    del fs[key]
                continue
            if leaf.startswith(".wh."):
                target = (d + "/" if d else "") + leaf[4:]
                for key in [x for x in fs if x == target or x.startswith(target + "/")]:
                    del fs[key]
                continue
            if k != "dir" and p in fs and fs[p][0] == "dir":
                for key in [x for x in fs if x.startswith(p + "/")]:
                    del fs[key]
            fs[p] = (k, link, size, lname)
    return fs, missing


def walk_no_symlink(fs, path):
    """Each component must exist; none may be a symlink. Returns (ok, reason, final_kind)."""
    parts = path.split("/")
    for i in range(1, len(parts) + 1):
        sub = "/".join(parts[:i])
        ent = fs.get(sub)
        if ent is None:
            # parent dirs may be implicit in some layer tars; only the leaf must exist
            if i == len(parts):
                return False, f"/{sub} does not exist as a file in any layer", None
            if not any(x.startswith(sub + "/") for x in fs):
                return False, f"/{sub} does not exist", None
            continue
        if ent[0] == "symlink":
            return False, f"/{sub} is a symlink -> {ent[1]} (portal does not resolve it)", None
    return True, "", fs[path][0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive", help="docker save tar(.gz) or - for stdin")
    ap.add_argument("--cmd", default='["bash", "/code/predict.sh"]', help="expected Cmd as JSON")
    ap.add_argument("--json", help="write the report here")
    a = ap.parse_args()
    t0 = time.time()
    errors, warnings = [], []
    try:
        small, layers, captured = scan(a.archive)
    except Exception as e:  # noqa: BLE001
        print(f"FAIL: cannot read archive: {e!r}")
        sys.exit(2)
    cfg_name, order, err = pick_manifest(small)
    report = {"archive": a.archive}
    if err:
        errors.append(err)
    else:
        cfg = small.get(cfg_name, {})
        c = cfg.get("config", {})
        report.update(
            os=cfg.get("os"), architecture=cfg.get("architecture"),
            cmd=c.get("Cmd"), entrypoint=c.get("Entrypoint"), workdir=c.get("WorkingDir"),
            layers=len(order),
        )
        if (cfg.get("os"), cfg.get("architecture")) != ("linux", "amd64"):
            errors.append(f"platform {cfg.get('os')}/{cfg.get('architecture')} != linux/amd64")
        if c.get("Entrypoint"):
            errors.append(f"Entrypoint must be empty, got {c.get('Entrypoint')}")
        want = json.loads(a.cmd)
        if c.get("Cmd") != want:
            errors.append(f"Cmd {c.get('Cmd')} != expected {want}")
        fs, missing = build_fs(order, layers)
        if missing:
            errors.append(f"{len(missing)} layer(s) of the manifest not found/readable: {missing[:3]}")
        code = fs.get("code")
        report["code_entry"] = code[:2] if code else None
        if code is None or code[0] != "dir":
            errors.append(f"/code is not a real directory: {code[:2] if code else 'absent'}")
        script = None
        for tok in want:
            if tok.startswith("/") and tok.endswith(".sh"):
                script = tok.lstrip("/")
        for path in sorted(set(REQUIRED + ([script] if script else []))):
            ok, why, k = walk_no_symlink(fs, path)
            if not ok:
                errors.append(why)
            elif k not in ("file", "hardlink"):
                errors.append(f"/{path} is a {k}, not a regular file")
            elif fs[path][2] == 0 and k == "file":
                errors.append(f"/{path} is empty")
        for p, (k, link, _s, _l) in fs.items():
            if (p == "code" or p.startswith("code/")) and k == "symlink":
                if link.startswith("/"):
                    errors.append(f"absolute symlink /{p} -> {link}")
                else:
                    depth = p.count("/")
                    if link.count("..") >= depth:
                        errors.append(f"symlink /{p} -> {link} leaves /code")
                    else:
                        warnings.append(f"relative symlink /{p} -> {link}")
        texts = {}
        for lname in order:
            texts.update(captured.get(lname, {}))
        for name, text in texts.items():
            if fs.get(name, ("",))[0] != "file":
                continue
            for ref in sorted(set(re.findall(r"/code/[A-Za-z0-9_./-]+", text))):
                ref = ref.rstrip("./").lstrip("/")
                ok, why, _k = walk_no_symlink(fs, ref) if ref in fs else (False, f"/{ref} (named in /{name}) not in image", None)
                if not ok:
                    errors.append(why)
        report["fs_entries"] = len(fs)
    report.update(errors=errors, warnings=warnings[:50], seconds=round(time.time() - t0, 1),
                  verdict="PASS" if not errors else "FAIL")
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()
