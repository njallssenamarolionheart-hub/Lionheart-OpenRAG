"""Optional offline CPU OCR via an explicitly configured Tesseract executable."""
import argparse
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


class CPUOCR:
    def __init__(self, executable="tesseract", language="eng", tessdata=None):
        self.exe=shutil.which(executable)
        if not self.exe:
            raise RuntimeError("Tesseract executable not found.")
        if not language.isascii() or not language.replace("+","").replace("_","").isalnum():
            raise ValueError("Invalid OCR language.")
        self.language=language
        self.tessdata=tessdata

    def image_text(self,path):
        p=Path(path).resolve(strict=True)
        if p.suffix.lower() not in {".png",".jpg",".jpeg",".tif",".tiff",".bmp",".webp"}:
            raise ValueError("Unsupported image format.")
        args=[self.exe,str(p),"stdout","-l",self.language]
        if self.tessdata:
            args+=["--tessdata-dir",str(self.tessdata)]
        r=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=120)
        if r.returncode:
            raise RuntimeError("Local OCR failed; check executable and language data.")
        if not r.stdout.strip():
            raise ValueError("OCR produced no text.")
        return r.stdout

    def pdf_pages(self,path):
        import pypdfium2
        pdf=pypdfium2.PdfDocument(str(Path(path).resolve(strict=True)))
        try:
            with TemporaryDirectory() as d:
                for i in range(len(pdf)):
                    page=pdf[i]
                    try:
                        bitmap=page.render(scale=2.5)
                        try:
                            p=Path(d)/"page.png"
                            bitmap.to_pil().save(p)
                            yield i+1,self.image_text(p)
                        finally:bitmap.close()
                    finally:page.close()
        finally:pdf.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("--output-dir",required=True)
    p.add_argument("--executable",default="tesseract")
    p.add_argument("--language",default="eng")
    p.add_argument("--tessdata")
    a=p.parse_args()
    engine=CPUOCR(a.executable,a.language,a.tessdata)
    root=Path(a.output_dir)
    root.mkdir(parents=True,exist_ok=False)
    if Path(a.source).suffix.lower()==".pdf":
        for i,text in engine.pdf_pages(a.source):
            (root/f"page-{i}.md").write_text(text,encoding="utf-8")
    else:
        (root/"image.md").write_text(engine.image_text(a.source),encoding="utf-8")


if __name__=="__main__":
    main()
