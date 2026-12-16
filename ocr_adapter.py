"""Explicit, local-only DeepSeek OCR 2 adapter.

Requires separately provisioned, reviewed local model files and a compatible GPU
runtime. Never automatically downloads or executes a remote model repository.
"""
from pathlib import Path
from tempfile import TemporaryDirectory


def read_ocr_result(path):
    """Read the Markdown result produced by an OCR run."""
    path = Path(path)
    if path.suffix.lower() not in {".md", ".mmd", ".txt"}:
        raise ValueError("Expected a text or Markdown OCR result")
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError("OCR returned no text")
    return text


class DeepSeekOCR:
    def __init__(self, model_dir, *, allow_reviewed_code=False):
        path = Path(model_dir).resolve()
        if not allow_reviewed_code:
            raise ValueError("Explicit approval of reviewed local model code is required")
        if not path.is_dir() or not (path / "config.json").is_file() or not list(path.glob("*.safetensors")):
            raise ValueError("Local DeepSeek OCR model configuration and weights are required")
        import torch
        from transformers import AutoModel, AutoTokenizer
        if not torch.cuda.is_available():
            raise RuntimeError("A compatible CUDA runtime is required")
        self.tokenizer = AutoTokenizer.from_pretrained(str(path), local_files_only=True, trust_remote_code=True)
        self.model = AutoModel.from_pretrained(str(path), local_files_only=True,
            trust_remote_code=True, use_safetensors=True, _attn_implementation="flash_attention_2")
        self.model = self.model.eval().cuda().to(torch.bfloat16)

    def image_text(self, image):
        image = Path(image).resolve(strict=True)
        if image.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".tiff"}:
            raise ValueError("Expected a supported image")
        with TemporaryDirectory() as out:
            result = self.model.infer(self.tokenizer,
                prompt="<image>\n<|grounding|>Convert the document to markdown. ",
                image_file=str(image), output_path=out, base_size=1024,
                image_size=768, crop_mode=True, save_results=True)
            files = sorted(p for p in Path(out).rglob("*") if p.suffix.lower() in {".mmd", ".md"})
            if len(files) == 1:
                return read_ocr_result(files[0])
            if isinstance(result,str) and result.strip():
                return result
            raise RuntimeError("OCR did not return an unambiguous text result")

    def pdf_pages(self, pdf):
        """Rasterize each PDF page locally; yield page labels and OCR text."""
        import pypdfium2
        document = pypdfium2.PdfDocument(str(Path(pdf).resolve(strict=True)))
        try:
            with TemporaryDirectory() as out:
                for i in range(len(document)):
                    page = document[i]
                    try:
                        bitmap = page.render(scale=2)
                        try:
                            image = Path(out) / "page.png"
                            bitmap.to_pil().save(image)
                            yield f"#page={i+1}", self.image_text(image)
                        finally:
                            bitmap.close()
                    finally:
                        page.close()
        finally:
            document.close()


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("--model-dir",required=True)
    p.add_argument("--output-dir",required=True)
    p.add_argument("--allow-reviewed-code",action="store_true")
    a=p.parse_args()
    source=Path(a.source).resolve(strict=True)
    output=Path(a.output_dir)
    if output.exists():
        p.error("Choose a new output directory; existing files will not be overwritten")
    model=DeepSeekOCR(a.model_dir,allow_reviewed_code=a.allow_reviewed_code)
    output.mkdir(parents=True,exist_ok=False)
    if source.suffix.lower()==".pdf":
        for label,body in model.pdf_pages(source):
            (output / ("page-"+label.split("=")[1]+".md")).write_text(body,encoding="utf-8")
    else:
        (output / "image.md").write_text(model.image_text(source),encoding="utf-8")
    print("OCR results saved to",output)


if __name__=="__main__":
    main()
