from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyPDF2 import PdfReader


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Batch convert all pages of all PDFs into one markdown file per PDF"
    )

    parser.add_argument(
        "--input-dir",
        default="/root/work/itmorn/MinerU-IndustryBench/教育赛题/教材文档",
        help="Directory containing PDF files",
    )

    parser.add_argument(
        "--output-dir",
        default="/root/work/itmorn/MinerU-IndustryBench/samples/output/textbooks_md",
        help="Directory for converted markdown files",
    )

    parser.add_argument(
        "--language",
        default="ch",
        help="document language",
    )

    parser.add_argument(
        "--chunk-pages",
        type=int,
        default=10,
        help="number of pages to recognize per MinerU request",
    )

    parser.add_argument(
        "--poll-seconds",
        type=float,
        default=3.0,
        help="poll interval",
    )

    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=600.0,
        help="timeout per chunk",
    )

    parser.add_argument(
        "--enable-ocr",
        action="store_true",
        help="force OCR",
    )

    parser.add_argument(
        "--disable-table",
        action="store_true",
        help="disable table recognition",
    )

    parser.add_argument(
        "--disable-formula",
        action="store_true",
        help="disable formula recognition",
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="overwrite existing markdown files",
    )

    return parser.parse_args()


def log(message: str) -> None:
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[Batch][{now}] {message}", flush=True)


def format_seconds(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"

    minutes = int(seconds // 60)
    remain = seconds % 60
    return f"{minutes}m {remain:.1f}s"


def count_pdf_pages(pdf_path: Path) -> int:
    reader = PdfReader(str(pdf_path))
    return len(reader.pages)


def build_recognize_cmd(
    *,
    recognize_script: Path,
    pdf_path: Path,
    output_md: Path,
    start_page: int,
    pages: int,
    args: argparse.Namespace,
) -> list[str]:
    cmd = [
        sys.executable,
        str(recognize_script),
        "--mode",
        "agent-file",
        "--input-file",
        str(pdf_path),
        "--output-md",
        str(output_md),
        "--start-page",
        str(start_page),
        "--pages",
        str(pages),
        "--language",
        args.language,
        "--poll-seconds",
        str(args.poll_seconds),
        "--timeout-seconds",
        str(args.timeout_seconds),
    ]

    if args.enable_ocr:
        cmd.append("--enable-ocr")

    if args.disable_table:
        cmd.append("--disable-table")

    if args.disable_formula:
        cmd.append("--disable-formula")

    return cmd


def append_chunk_markdown(
    *,
    final_md: Path,
    chunk_md: Path,
    pdf_name: str,
    start_page: int,
    pages: int,
    total_pages: int,
) -> None:
    chunk_text = chunk_md.read_text(encoding="utf-8")

    start_no = start_page + 1
    end_no = start_page + pages

    with final_md.open("a", encoding="utf-8") as f:
        f.write("\n\n")
        f.write("---\n\n")
        f.write(f"# {pdf_name} - Pages {start_no}-{end_no} / {total_pages}\n\n")
        f.write(chunk_text.strip())
        f.write("\n")


def main() -> None:
    batch_start_time = time.monotonic()
    args = parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    recognize_script = Path(__file__).resolve().parent / "mineru_pdf_recognize.py"

    log("Batch script started")
    log(f"Input directory: {input_dir}")
    log(f"Output directory: {output_dir}")
    log(f"Recognizer script: {recognize_script}")
    log(f"Language: {args.language}")
    log(f"Chunk pages: {args.chunk_pages}")
    log(f"Poll seconds: {args.poll_seconds}")
    log(f"Timeout seconds: {args.timeout_seconds}")
    log(f"Enable OCR: {args.enable_ocr}")
    log(f"Enable table: {not args.disable_table}")
    log(f"Enable formula: {not args.disable_formula}")
    log(f"Overwrite: {args.overwrite}")

    if args.chunk_pages <= 0:
        raise SystemExit(f"--chunk-pages must be > 0, got: {args.chunk_pages}")

    if not input_dir.exists():
        raise SystemExit(f"Input directory does not exist: {input_dir}")

    if not recognize_script.exists():
        raise SystemExit(f"Recognizer script not found: {recognize_script}")

    pdf_files = sorted(input_dir.glob("*.pdf"))

    if not pdf_files:
        raise SystemExit(f"No PDF files found in: {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)

    total_pdfs = len(pdf_files)
    success: list[Path] = []
    failed: list[tuple[Path, str]] = []

    log(f"Found PDF files: {total_pdfs}")
    log(
        "Mode: recognize every PDF by chunks, "
        f"{args.chunk_pages} pages per request, then merge into one markdown per PDF"
    )

    for pdf_idx, pdf_path in enumerate(pdf_files, start=1):
        pdf_start_time = time.monotonic()
        final_md = output_dir / f"{pdf_path.stem}.md"

        log("")
        log("=" * 80)
        log(f"PDF {pdf_idx}/{total_pdfs}: {pdf_path.name}")
        log(f"PDF path: {pdf_path}")
        log(f"Output markdown: {final_md}")

        if final_md.exists() and not args.overwrite:
            log(f"SKIP: output already exists: {final_md}")
            success.append(pdf_path)
            continue

        try:
            total_pages = count_pdf_pages(pdf_path)
        except Exception as exc:
            failed.append((pdf_path, f"failed to read PDF pages: {exc}"))
            log(f"FAIL: cannot read page count: {pdf_path.name}: {exc}")
            continue

        if total_pages <= 0:
            failed.append((pdf_path, "PDF has no pages"))
            log(f"FAIL: PDF has no pages: {pdf_path.name}")
            continue

        total_chunks = (total_pages + args.chunk_pages - 1) // args.chunk_pages

        log(f"Total pages: {total_pages}")
        log(f"Total chunks: {total_chunks}")
        log(f"Chunk size: {args.chunk_pages} pages")

        temp_dir = Path(tempfile.mkdtemp(prefix="mineru_batch_chunks_"))
        log(f"Temporary directory: {temp_dir}")

        success_pages = 0
        success_chunks = 0
        failed_chunks: list[tuple[int, int, int, int]] = []

        try:
            if final_md.exists():
                log(f"Removing old output markdown: {final_md}")
                final_md.unlink()

            final_md.parent.mkdir(parents=True, exist_ok=True)

            with final_md.open("w", encoding="utf-8") as f:
                f.write(f"# {pdf_path.stem}\n\n")
                f.write(f"- Source PDF: `{pdf_path.name}`\n")
                f.write(f"- Total pages: {total_pages}\n")
                f.write(f"- Chunk pages: {args.chunk_pages}\n")

            for chunk_idx, start_page in enumerate(
                range(0, total_pages, args.chunk_pages),
                start=1,
            ):
                chunk_start_time = time.monotonic()

                actual_pages = min(args.chunk_pages, total_pages - start_page)
                start_no = start_page + 1
                end_no = start_page + actual_pages

                chunk_output_md = temp_dir / (
                    f"{pdf_path.stem}_pages_{start_no:04d}_{end_no:04d}.md"
                )

                log("")
                log(
                    f"Chunk {chunk_idx}/{total_chunks}: "
                    f"pages {start_no}-{end_no}/{total_pages}"
                )
                log(f"Chunk output markdown: {chunk_output_md}")

                cmd = build_recognize_cmd(
                    recognize_script=recognize_script,
                    pdf_path=pdf_path,
                    output_md=chunk_output_md,
                    start_page=start_page,
                    pages=actual_pages,
                    args=args,
                )

                log("Running command:")
                log(" ".join(str(part) for part in cmd))

                result = subprocess.run(cmd)
                chunk_elapsed = time.monotonic() - chunk_start_time

                if result.returncode != 0:
                    failed_chunks.append(
                        (start_page, actual_pages, end_no, result.returncode)
                    )
                    log(
                        f"Chunk {chunk_idx}/{total_chunks} FAILED: "
                        f"pages {start_no}-{end_no}, "
                        f"exit={result.returncode}, "
                        f"elapsed={format_seconds(chunk_elapsed)}"
                    )
                    continue

                if not chunk_output_md.exists():
                    failed_chunks.append((start_page, actual_pages, end_no, -1))
                    log(
                        f"Chunk {chunk_idx}/{total_chunks} FAILED: "
                        f"pages {start_no}-{end_no}, "
                        f"output markdown not found, "
                        f"elapsed={format_seconds(chunk_elapsed)}"
                    )
                    continue

                append_chunk_markdown(
                    final_md=final_md,
                    chunk_md=chunk_output_md,
                    pdf_name=pdf_path.stem,
                    start_page=start_page,
                    pages=actual_pages,
                    total_pages=total_pages,
                )

                success_pages += actual_pages
                success_chunks += 1

                log(
                    f"Chunk {chunk_idx}/{total_chunks} OK: "
                    f"pages {start_no}-{end_no}, "
                    f"pages_done={success_pages}/{total_pages}, "
                    f"elapsed={format_seconds(chunk_elapsed)}"
                )

            pdf_elapsed = time.monotonic() - pdf_start_time

            if failed_chunks:
                failed_detail = ", ".join(
                    f"pages={start_page + 1}-{end_no}, exit={code}"
                    for start_page, _actual_pages, end_no, code in failed_chunks
                )

                failed.append((pdf_path, failed_detail))

                log(
                    f"PARTIAL FAIL: {pdf_path.name}, "
                    f"success_chunks={success_chunks}/{total_chunks}, "
                    f"success_pages={success_pages}/{total_pages}, "
                    f"failed_chunks={len(failed_chunks)}, "
                    f"elapsed={format_seconds(pdf_elapsed)}"
                )
            else:
                success.append(pdf_path)
                log(
                    f"PDF OK: {pdf_path.name} -> {final_md}, "
                    f"chunks={success_chunks}/{total_chunks}, "
                    f"pages={success_pages}/{total_pages}, "
                    f"elapsed={format_seconds(pdf_elapsed)}"
                )

        finally:
            log(f"Removing temporary directory: {temp_dir}")
            shutil.rmtree(temp_dir, ignore_errors=True)

    batch_elapsed = time.monotonic() - batch_start_time

    log("")
    log("=" * 80)
    log("Batch finished")
    log(f"PDF success: {len(success)}")
    log(f"PDF failed: {len(failed)}")
    log(f"Total elapsed: {format_seconds(batch_elapsed)}")

    if failed:
        log("Failed PDFs:")
        for file_path, reason in failed:
            log(f"  - {file_path.name}: {reason}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()