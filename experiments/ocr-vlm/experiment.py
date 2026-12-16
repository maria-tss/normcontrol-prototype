import argparse, json, re, subprocess, time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT=Path(__file__).resolve().parent
MODEL="HuggingFaceTB/SmolVLM-256M-Instruct"
CASES=[("clean","AB-1234", 26, 0),("slight-skew","KT-4712",25, 2),("low-contrast","NM-5803",21,-3),("small-blurred","RX-2097",16,1)]

def build():
    for name,value,size,angle in CASES:
        img=Image.new("RGB",(640,180),"#f9f8f2")
        d=ImageDraw.Draw(img)
        font=ImageFont.truetype("DejaVuSans.ttf",size)
        ink="#777" if name=="low-contrast" else "#121212"
        d.text((40,27),"SYNTHETIC TEST SHEET",fill=ink,font=font)
        d.text((40,80),"Test ID: "+value,fill=ink,font=font)
        d.text((40,132),"Result: PASS",fill=ink,font=font)
        if angle: img=img.rotate(angle,resample=Image.Resampling.BICUBIC,fillcolor="#f9f8f2")
        if "blurred" in name: img=img.filter(ImageFilter.GaussianBlur(1.25))
        img.save(ROOT/"data"/(name+".png"))
    (ROOT/"data"/"ground-truth.json").write_text(json.dumps({x[0]:x[1] for x in CASES},indent=2)+"\n")

def match(text):
    hit=re.search(r"\b[A-Z]{2}\s*[-–]\s*\d{4}\b",text.upper())
    return re.sub(r"\s","",hit[0].replace("–","-")) if hit else None

def run_vlm(path):
    import torch, transformers
    from transformers import AutoModelForImageTextToText, AutoProcessor
    torch.set_num_threads(4)
    t=time.perf_counter()
    processor=AutoProcessor.from_pretrained(path,local_files_only=True)
    model=AutoModelForImageTextToText.from_pretrained(path,local_files_only=True).eval()
    load=round((time.perf_counter()-t)*1000)
    def predict(p):
        img=Image.open(p).convert("RGB")
        messages=[{"role":"user","content":[{"type":"image"},{"type":"text","text":"Read the value printed after Test ID: in this scan. Return only the ID. Do not invent missing letters or digits."}]}]
        prompt=processor.apply_chat_template(messages,chat_template=processor.tokenizer.chat_template,add_generation_prompt=True)
        inp=processor(text=prompt,images=[img],return_tensors="pt")
        with torch.inference_mode(): out=model.generate(**inp,max_new_tokens=18,do_sample=False)
        return processor.batch_decode(out[:,inp.input_ids.shape[1]:],skip_special_tokens=True)[0].strip()
    return predict,{"model":MODEL,"snapshot":"2dc2b1f7d13f6ba939bdb21811852ffb5f066727" if Path(path).name == "smolvlm-256m" else ((Path(path)/"revision.txt").read_text().strip() if (Path(path)/"revision.txt").exists() else "local snapshot; revision not recorded"),"torch":torch.__version__,"transformers":transformers.__version__,"load_ms":load}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--vlm-path",type=Path)
    p.add_argument("--output",default="results.json")
    args=p.parse_args()
    build()
    meta={"scope":"four synthetic scans; not customer data","metric":"exact value after normalization; failed extraction is false",
          "tesseract":subprocess.check_output(["tesseract","--version"],text=True).splitlines()[0],
          "vlm":{"status":"NOT RUN","reason":"No locally cached model was supplied."}}
    pred=None
    if args.vlm_path:
        pred,details=run_vlm(args.vlm_path)
        meta["vlm"]={"status":"RUN",**details}
    rows=[]
    for name,expected,*_ in CASES:
        path=ROOT/"data"/(name+".png")
        methods={"ocr":lambda p:subprocess.check_output(["tesseract",str(p),"stdout","-l","eng","--psm","6"],text=True)}
        if pred:methods["vlm"]=pred
        for method,fn in methods.items():
            t=time.perf_counter(); raw=fn(path); ms=round((time.perf_counter()-t)*1000)
            got=match(raw)
            rows.append(dict(case=name,method=method,expected=expected,parsed=got,correct=got==expected,ms=ms,raw=raw))
    meta["results"]=rows
    (ROOT/args.output).write_text(json.dumps(meta,indent=2,ensure_ascii=False)+"\n")
    for x in rows: print(x["case"],x["method"],x["expected"],x["parsed"],x["correct"],x["ms"])
if __name__=="__main__":main()
