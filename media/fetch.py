"""Wikimedia Commons files, only under licences that allow commercial use and changes.
Accepted: public domain, CC0, CC BY. Share-alike, non-commercial and unknown licences are refused."""
import json,os,re,subprocess,time,urllib.parse,urllib.request
UA="WhyItWorks-media/1.0 (https://github.com/gabcuriel/whybuilt-media)"
API="https://commons.wikimedia.org/w/api.php?"
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=120)
def api(**k):
    for i in range(7):
        d=json.load(get(API+urllib.parse.urlencode(dict(k,action="query",format="json",formatversion=2))))
        if "error" not in d:return d
        time.sleep(10+10*i)
    print('API busy',k.get('srsearch'));return {'query':{'search':[],'pages':[]}}
strip=lambda s:re.sub(r"\s+"," ",re.sub("<[^>]+>","",s or "")).strip()
def info(title):
    p=api(titles=title,prop="imageinfo",iiprop="url|size|extmetadata|mime")["query"]["pages"][0]
    i=p["imageinfo"][0];m={k:strip(str(v.get("value"))) for k,v in i["extmetadata"].items()}
    return dict(title=p["title"],page=i["descriptionurl"],url=i["url"].split("?")[0],w=i["width"],h=i["height"],size=i["size"],
      duration=i.get("duration"),licence=m.get("LicenseShortName",""),licence_url=m.get("LicenseUrl",""),author=m.get("Artist",""),credit=m.get("Credit",""),date=m.get("DateTimeOriginal",""),description=m.get("ImageDescription","")[:400])
def ok(l):
    l=l.lower();return "sa" not in l.replace("-"," ").split() and "nc" not in l.replace("-"," ").split() and (l.startswith("public domain") or l.startswith("cc0") or l.startswith("cc by") or l.startswith("pd"))
job=json.load(open("media/job.json"));os.makedirs("out",exist_ok=True);cred=[];found={}
for q in job.get("search",[]):
    r=api(list="search",srnamespace=6,srlimit=25,srsearch=q)["query"]["search"];rows=[]
    for x in r:
        try:
            i=info(x["title"])
            if ok(i["licence"]) and i["w"]>=900:rows.append({k:i[k] for k in("title","w","h","duration","licence","author","date","description")})
        except Exception as e:print("skip",x["title"],e)
        time.sleep(.3)
    found[q]=rows
json.dump(found,open("out/search.json","w"),indent=1,ensure_ascii=False)
for f in job.get("files",[]):
    i=info(f["title"])
    if not ok(i["licence"]):print("REFUSED",i["title"],i["licence"]);continue
    n=f["name"];src=i["url"];cred.append(dict(name=n,**i));print(n,i["licence"],i["size"]>>20,"MB")
    if i["size"]<250<<20:
        src="/tmp/"+n+os.path.splitext(src)[1]
        with get(i["url"]) as r,open(src,"wb") as o:
            while b:=r.read(1<<20):o.write(b)
    ua=[] if src.startswith("/tmp") else ["-user_agent",UA]
    if f.get("still"):subprocess.run(["ffmpeg","-v","error","-y","-i",src,"-vf","scale='min(2600,iw)':-2","-q:v","2",f"out/{n}.jpg"]);continue
    for c,(s,d) in enumerate(f.get("cuts",[])):
        subprocess.run(["ffmpeg","-v","error","-y",*ua,"-ss",str(s),"-i",src,"-t",str(d),"-an","-c:v","libx264","-crf","15","-preset","medium","-pix_fmt","yuv420p",f"out/{n}_{c}.mp4"])
    if e:=f.get("sheet"):
        a,b=f.get("range",[0,i["duration"]])
        subprocess.run(["ffmpeg","-v","error","-y",*ua,"-ss",str(a),"-t",str(b-a),"-i",src,"-vf",f"fps=1/{e},scale=320:-2,drawtext=text='%{{pts\\:flt\\:{a}}}':fontcolor=yellow:box=1:boxcolor=black:fontsize=22,tile=6x8","-q:v","3",f"out/{n}_sheet_%d.jpg"])
json.dump(cred,open("out/credits.json","w"),indent=1,ensure_ascii=False)
