import zipfile, re, sys, posixpath
def check(path):
    z=zipfile.ZipFile(path); names=set(z.namelist()); problems=[]
    for n in names:
        if n.endswith(".rels") or not n.endswith((".xml",".vml")): continue
        d,b=posixpath.split(n); rel=posixpath.join(d,"_rels",b+".rels") if d else f"_rels/{b}.rels"
        txt=z.read(n).decode("utf8","ignore")
        ids=set(re.findall(r'(?:r:id|r:embed|r:link|r:pict)="([^"]+)"',txt))
        if not ids: continue
        if rel not in names: problems.append((n,"geen rels",ids)); continue
        have=set(re.findall(r'Id="([^"]+)"',z.read(rel).decode()))
        miss=ids-have
        if miss: problems.append((n,"ontbrekend",miss))
        for t,tm in re.findall(r'Target="([^"]+)"(?:[^>]*TargetMode="(External)")?',z.read(rel).decode()):
            if tm: continue
            tgt=t.lstrip("/") if t.startswith("/") else posixpath.normpath(posixpath.join(d,t))
            if tgt not in names: problems.append((rel,"target bestaat niet",tgt))
    return problems
if __name__=="__main__":
    for p in sys.argv[1:]: print(p, check(p) or "OK")
