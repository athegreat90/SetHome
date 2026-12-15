"""Static binary-compat check: every net/minecraft, net/neoforged, com/mojang member the mod jar references must exist in <libs dir>.
usage: linkcheck.py <mod jar> <server dir>"""
import pathlib, re, subprocess, sys, tempfile, zipfile

import os
JAVAP = os.path.join(os.environ["JAVA_HOME"], "bin", "javap") if os.environ.get("JAVA_HOME") else "javap"
mod, root = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
cp = ";".join(str(p) for p in root.rglob("*.jar") if "installer" not in p.name)
OWN = re.compile(r"^(net/minecraft|net/neoforged|com/mojang)/")

tmp = pathlib.Path(tempfile.mkdtemp()); zipfile.ZipFile(mod).extractall(tmp)
classes = [str(p) for p in tmp.rglob("*.class")]
out = subprocess.run([JAVAP, "-c", "-p", *classes], capture_output=True, text=True, errors="replace").stdout
refs = set()
for m in re.finditer(r"//\s+(Method|InterfaceMethod|Field)\s+([^\s]+?)\.([^\s:]+):(\S+)", out):
    kind, owner, name, desc = m.groups()
    if OWN.match(owner.strip('"')): refs.add((owner.strip('"'), name.strip('"'), desc, kind))
for m in re.finditer(r"//\s+class\s+([^\s]+)", out):
    if OWN.match(m.group(1)): refs.add((m.group(1), "<class>", "", "Class"))
owners = sorted({r[0] for r in refs if not r[0].startswith("[")})

cache = {}
def load(names):
    todo = [n for n in names if n not in cache]
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        res = subprocess.run([JAVAP, "-p", "-s", "-cp", cp, *[n.replace("/", ".") for n in batch]], capture_output=True, text=True, errors="replace")
        text = res.stdout
        blocks = re.split(r"(?m)^(?=(?:Compiled from .*\n)?(?:public |protected |private |static |final |abstract |sealed |non-sealed )*(?:class|interface|enum|record) )", text)
        for b in blocks:
            head = b.split("{", 1)[0]
            while re.search(r"<[^<>]*>", head): head = re.sub(r"<[^<>]*>", "", head)
            h = re.search(r"(?:class|interface|enum|record) (\S+)(?: extends (.+?))?(?: implements (.+?))?\s*$", head.strip().split("\n")[-1])
            if not h: continue
            name = h.group(1).replace(".", "/")
            supers = []
            for g in (h.group(2), h.group(3)):
                if g: supers += [x.strip().replace(".", "/") for x in g.split(",") if x.strip()]
            members = set()
            lines = b.split("\n")
            for i in range(len(lines) - 1):
                nxt = lines[i + 1].strip()
                if not nxt.startswith("descriptor:"): continue
                decl, desc = lines[i].strip().rstrip(";"), nxt.split(None, 1)[1].strip()
                if "(" in decl:
                    nm = decl.split("(")[0].split()[-1]
                    members.add(("<init>" if "." in nm or nm == name.split("/")[-1].split("$")[-1] else nm, desc))
                else:
                    members.add((decl.split()[-1], desc))
            cache[name] = (supers, members)
        for n in batch: cache.setdefault(n, None)
def has(owner, name, desc, seen=None):
    seen = seen or set()
    if owner in seen: return False
    seen.add(owner); load([owner]); e = cache.get(owner)
    if e is None: return False
    supers, members = e
    if name == "<class>" or (name, desc) in members: return True
    load(supers)
    return any(has(s, name, desc, seen) for s in supers)

load(owners)
missing = sorted(r for r in refs if not r[0].startswith("[") and not has(r[0], r[1], r[2]))
print(f"{len(refs)} references to {len(owners)} Minecraft/NeoForge classes checked; missing: {len(missing)}")
for r in missing: print("  MISSING", r[3], r[0], r[1], r[2])
