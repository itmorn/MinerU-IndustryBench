from __future__ import annotations

import argparse
import os
import tempfile
import time
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import requests
from PyPDF2 import PdfReader, PdfWriter


# 直接把你的 MinerU Token 填在这里即可（用于 precision-url 模式）
# 建议后续改成从环境变量 MINERU_TOKEN 读取，避免把 token 写死在代码里
MINERU_API_KEY = "eyJ0eXBlIjoiSldUIiwiYWxnIjoiSFM1MTIifQ.eyJqdGkiOiI4MDIwMDAwMCIsInJvbCI6IlJPTEVfUkVHSVNURVIiLCJpc3MiOiJPcGVuWExhYiIsImlhdCI6MTc3ODY4ODIwMywiY2xpZW50SWQiOiJsa3pkeDU3bnZ5MjJqa3BxOXgydyIsInBob25lIjoiMTgyMjEwMjE2NzkiLCJvcGVuSWQiOm51bGwsInV1aWQiOiIyOTY3OTMyNi00ZWRjLTRmZjctYmE2NC1mZjIwMDUzYTI0MTciLCJlbWFpbCI6IiIsImV4cCI6MTc4NjQ2NDIwM30.bkLI1b50IjbOsV388ko8x_n65XRWWDV70jV0VAgsDVqLXFM5tkMcVFe9fPUvsWl79Ne1uXCqvvNTypu1t-mtKQ"


class MinerUError(RuntimeError):
    pass


@dataclass(frozen=True)
class MinerUResult:
    markdown: str
    source: str
    raw: dict[str, Any]


def log(message: str) -> None:
    """统一打印日志。"""
    print(f"[MinerU] {message}", flush=True)


class MinerUClient:
    agent_base_url = "https://mineru.net/api/v1/agent"
    precision_base_url = "https://mineru.net/api/v4"

    def __init__(self, *, poll_seconds: float = 3.0, timeout_seconds: float = 600.0) -> None:
        self.poll_seconds = poll_seconds
        self.timeout_seconds = timeout_seconds

    def parse_agent_url(
        self,
        url: str,
        *,
        language: str,
        page_range: str,
        enable_table: bool = True,
        enable_formula: bool = True,
        is_ocr: bool = False,
    ) -> MinerUResult:
        log(f"提交 Agent URL 解析任务: url={url}, page_range={page_range}")

        response = requests.post(
            f"{self.agent_base_url}/parse/url",
            json={
                "url": url,
                "language": language,
                "page_range": page_range,
                "enable_table": enable_table,
                "enable_formula": enable_formula,
                "is_ocr": is_ocr,
            },
            timeout=30,
        )

        task_id = self._task_id(response)
        log(f"Agent URL 任务已创建: task_id={task_id}")

        raw = self._poll_agent(task_id)
        markdown_url = raw["data"].get("markdown_url")
        if not markdown_url:
            raise MinerUError(f"Agent result did not include markdown_url: {raw}")

        log(f"下载 Markdown: {markdown_url}")
        markdown = requests.get(markdown_url, timeout=60).text

        return MinerUResult(markdown=markdown, source=markdown_url, raw=raw)

    def parse_agent_file(
        self,
        file_path: Path,
        *,
        language: str,
        page_range: str,
        enable_table: bool = True,
        enable_formula: bool = True,
        is_ocr: bool = False,
    ) -> MinerUResult:
        file_size_mb = file_path.stat().st_size / 1024 / 1024
        log(f"提交 Agent 文件解析任务: file={file_path}, size={file_size_mb:.2f}MB, page_range={page_range}")

        response = requests.post(
            f"{self.agent_base_url}/parse/file",
            json={
                "file_name": file_path.name,
                "language": language,
                "page_range": page_range,
                "enable_table": enable_table,
                "enable_formula": enable_formula,
                "is_ocr": is_ocr,
            },
            timeout=30,
        )

        data = self._data(response)
        task_id = data["task_id"]
        upload_url = data["file_url"]

        log(f"Agent 文件任务已创建: task_id={task_id}")
        log("开始上传临时 PDF...")

        with file_path.open("rb") as f:
            put_response = requests.put(upload_url, data=f, timeout=120)

        if put_response.status_code >= 400:
            raise MinerUError(f"File upload failed: HTTP {put_response.status_code}")

        log("临时 PDF 上传完成，开始轮询识别结果...")

        raw = self._poll_agent(task_id)
        markdown_url = raw["data"].get("markdown_url")
        if not markdown_url:
            raise MinerUError(f"Agent result did not include markdown_url: {raw}")

        log(f"下载 Markdown: {markdown_url}")
        markdown = requests.get(markdown_url, timeout=60).text

        return MinerUResult(markdown=markdown, source=markdown_url, raw=raw)

    def parse_precision_url(
        self,
        url: str,
        *,
        language: str,
        page_range: str,
        model_version: str = "vlm",
        enable_table: bool = True,
        enable_formula: bool = True,
        is_ocr: bool = False,
    ) -> MinerUResult:
        token = MINERU_API_KEY.strip() or os.getenv("MINERU_TOKEN", "").strip()
        if not token:
            raise MinerUError("Missing token. Please set MINERU_API_KEY in this script or MINERU_TOKEN env.")

        log(f"提交 Precision URL 解析任务: url={url}, page_range={page_range}, model_version={model_version}")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }

        response = requests.post(
            f"{self.precision_base_url}/extract/task",
            headers=headers,
            json={
                "url": url,
                "language": language,
                "page_ranges": page_range,
                "model_version": model_version,
                "enable_table": enable_table,
                "enable_formula": enable_formula,
                "is_ocr": is_ocr,
            },
            timeout=30,
        )

        task_id = self._task_id(response)
        log(f"Precision 任务已创建: task_id={task_id}")

        raw = self._poll_precision(task_id, headers)
        zip_url = raw["data"].get("full_zip_url")
        if not zip_url:
            raise MinerUError(f"Precision result did not include full_zip_url: {raw}")

        log(f"下载 Precision 结果 zip: {zip_url}")
        markdown = self._download_full_markdown(zip_url)

        return MinerUResult(markdown=markdown, source=zip_url, raw=raw)

    def _poll_agent(self, task_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + self.timeout_seconds
        attempt = 0

        while time.monotonic() < deadline:
            attempt += 1
            response = requests.get(f"{self.agent_base_url}/parse/{task_id}", timeout=30)
            raw = response.json()
            state = raw.get("data", {}).get("state")

            log(f"Agent 轮询中: task_id={task_id}, attempt={attempt}, state={state}")

            if state == "done":
                log(f"Agent 任务完成: task_id={task_id}")
                return raw

            if state == "failed":
                raise MinerUError(f"MinerU Agent task failed: {raw}")

            time.sleep(self.poll_seconds)

        raise MinerUError(f"Timed out waiting for Agent task {task_id}")

    def _poll_precision(self, task_id: str, headers: dict[str, str]) -> dict[str, Any]:
        deadline = time.monotonic() + self.timeout_seconds
        attempt = 0

        while time.monotonic() < deadline:
            attempt += 1
            response = requests.get(
                f"{self.precision_base_url}/extract/task/{task_id}",
                headers=headers,
                timeout=30,
            )
            raw = response.json()
            state = raw.get("data", {}).get("state")

            log(f"Precision 轮询中: task_id={task_id}, attempt={attempt}, state={state}")

            if state == "done":
                log(f"Precision 任务完成: task_id={task_id}")
                return raw

            if state == "failed":
                raise MinerUError(f"MinerU precision task failed: {raw}")

            time.sleep(self.poll_seconds)

        raise MinerUError(f"Timed out waiting for precision task {task_id}")

    def _task_id(self, response: requests.Response) -> str:
        return self._data(response)["task_id"]

    def _data(self, response: requests.Response) -> dict[str, Any]:
        if response.status_code >= 400:
            raise MinerUError(f"MinerU HTTP error {response.status_code}: {response.text[:500]}")

        raw = response.json()
        if raw.get("code") != 0:
            raise MinerUError(f"MinerU API error: {raw}")

        return raw["data"]

    def _download_full_markdown(self, zip_url: str) -> str:
        response = requests.get(zip_url, timeout=120)
        if response.status_code >= 400:
            raise MinerUError(f"Failed to download precision result zip: HTTP {response.status_code}")

        with zipfile.ZipFile(BytesIO(response.content)) as archive:
            names = archive.namelist()
            full_md_candidates = [name for name in names if name.endswith("full.md")]

            if not full_md_candidates:
                raise MinerUError(f"Result zip did not contain full.md. Files: {names[:20]}")

            full_md_name = full_md_candidates[0]
            log(f"读取 zip 内 Markdown: {full_md_name}")

            with archive.open(full_md_name) as f:
                return f.read().decode("utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Standalone MinerU PDF recognizer")

    parser.add_argument(
        "--input-url",
        help="Remote PDF URL. Used with --mode precision-url/agent-url",
    )

    parser.add_argument(
        "--input-file",
        default="/root/work/itmorn/MinerU-IndustryBench/教育赛题/教材文档/教材-北京出版社-数学-三年级下册.pdf",
        help="Local PDF path. Used with --mode agent-file",
    )

    parser.add_argument(
        "--mode",
        choices=["precision-url", "agent-url", "agent-file"],
        default="agent-file",
        help="MinerU API mode",
    )

    parser.add_argument(
        "--start-page",
        type=int,
        default=0,
        help="Start page index for local PDF splitting, 0-based. Default: 0",
    )

    parser.add_argument(
        "--pages",
        type=int,
        default=10,
        help="Number of pages to parse from --start-page. Default: 10",
    )

    parser.add_argument(
        "--output-md",
        default="/root/work/itmorn/MinerU-IndustryBench/samples/output/mineru_full.md",
        help="Output markdown path",
    )

    parser.add_argument(
        "--language",
        default="ch",
        help="Document language",
    )

    parser.add_argument(
        "--page-range",
        help=(
            "Page range passed directly to MinerU for URL modes, e.g. 1-10. "
            "For agent-file mode, this is ignored because local splitting uses --start-page and --pages."
        ),
    )

    parser.add_argument(
        "--poll-seconds",
        type=float,
        default=3.0,
        help="Polling interval",
    )

    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=600.0,
        help="Polling timeout",
    )

    parser.add_argument(
        "--enable-ocr",
        action="store_true",
        help="Force OCR",
    )

    parser.add_argument(
        "--disable-table",
        action="store_true",
        help="Disable table recognition",
    )

    parser.add_argument(
        "--disable-formula",
        action="store_true",
        help="Disable formula recognition",
    )

    return parser.parse_args()


def _build_subset_pdf(input_pdf: Path, start_page: int, page_count: int) -> tuple[Path, int, int]:
    """
    从原始 PDF 中截取一段页面，生成临时 PDF。

    参数:
        input_pdf: 原始 PDF 路径
        start_page: 起始页码，0-based
        page_count: 需要截取的页数

    返回:
        temp_path: 临时 PDF 路径
        used_pages: 实际截取页数
        total_pages: 原 PDF 总页数
    """
    if start_page < 0:
        raise ValueError(f"start_page must be >= 0, got {start_page}")

    if page_count <= 0:
        raise ValueError(f"page_count must be > 0, got {page_count}")

    if not input_pdf.exists():
        raise FileNotFoundError(f"Input PDF does not exist: {input_pdf}")

    reader = PdfReader(str(input_pdf))
    total_pages = len(reader.pages)

    if total_pages <= 0:
        raise ValueError(f"Input PDF has no pages: {input_pdf}")

    if start_page >= total_pages:
        raise ValueError(
            f"start_page out of range: start_page={start_page}, total_pages={total_pages}"
        )

    end_page_exclusive = min(start_page + page_count, total_pages)
    used_pages = end_page_exclusive - start_page

    writer = PdfWriter()

    for idx in range(start_page, end_page_exclusive):
        writer.add_page(reader.pages[idx])

    temp = tempfile.NamedTemporaryFile(prefix="mineru_subset_", suffix=".pdf", delete=False)
    temp_path = Path(temp.name)
    temp.close()

    with temp_path.open("wb") as f:
        writer.write(f)

    temp_size_mb = temp_path.stat().st_size / 1024 / 1024
    log(
        "已生成临时 PDF: "
        f"path={temp_path}, "
        f"source={input_pdf}, "
        f"total_pages={total_pages}, "
        f"start_page_0_based={start_page}, "
        f"end_page_0_based={end_page_exclusive - 1}, "
        f"used_pages={used_pages}, "
        f"size={temp_size_mb:.2f}MB"
    )

    return temp_path, used_pages, total_pages


def _is_size_limit_error(exc: MinerUError) -> bool:
    text = str(exc)
    return "err_code': -30001" in text or "file size exceeds lightweight API limit" in text


def main() -> None:
    args = parse_args()

    log("启动 MinerU PDF 识别脚本")
    log(f"mode={args.mode}")
    log(f"language={args.language}")
    log(f"enable_ocr={args.enable_ocr}")
    log(f"enable_table={not args.disable_table}")
    log(f"enable_formula={not args.disable_formula}")
    log(f"poll_seconds={args.poll_seconds}")
    log(f"timeout_seconds={args.timeout_seconds}")

    subset_path: Path | None = None

    client = MinerUClient(
        poll_seconds=args.poll_seconds,
        timeout_seconds=args.timeout_seconds,
    )

    enable_table = not args.disable_table
    enable_formula = not args.disable_formula

    try:
        if args.mode == "precision-url":
            if not args.input_url:
                raise SystemExit("--input-url is required for precision-url mode")

            page_range = args.page_range or f"1-{args.pages}"

            log("使用 precision-url 模式")
            log(f"input_url={args.input_url}")
            log(f"page_range={page_range}")

            result = client.parse_precision_url(
                args.input_url,
                language=args.language,
                page_range=page_range,
                enable_table=enable_table,
                enable_formula=enable_formula,
                is_ocr=args.enable_ocr,
            )

        elif args.mode == "agent-url":
            if not args.input_url:
                raise SystemExit("--input-url is required for agent-url mode")

            page_range = args.page_range or f"1-{args.pages}"

            log("使用 agent-url 模式")
            log(f"input_url={args.input_url}")
            log(f"page_range={page_range}")

            result = client.parse_agent_url(
                args.input_url,
                language=args.language,
                page_range=page_range,
                enable_table=enable_table,
                enable_formula=enable_formula,
                is_ocr=args.enable_ocr,
            )

        else:
            if not args.input_file:
                raise SystemExit("--input-file is required for agent-file mode")

            input_pdf = Path(args.input_file)

            log("使用 agent-file 模式")
            log(f"input_file={input_pdf}")
            log(f"start_page={args.start_page}，注意这里是 0-based")
            log(f"requested_pages={args.pages}")
            log(f"output_md={args.output_md}")

            current_pages = max(1, args.pages)
            last_exc: MinerUError | None = None

            while current_pages >= 1:
                log(
                    "准备截取 PDF: "
                    f"start_page_0_based={args.start_page}, "
                    f"try_pages={current_pages}"
                )

                subset_path, used_pages, total_pages = _build_subset_pdf(
                    input_pdf=input_pdf,
                    start_page=args.start_page,
                    page_count=current_pages,
                )

                # 因为传给 MinerU 的已经是截取后的临时 PDF，
                # 所以临时 PDF 内的页码永远从 1 开始。
                mineru_page_range = f"1-{used_pages}"

                try:
                    log(
                        "开始识别临时 PDF: "
                        f"original_total_pages={total_pages}, "
                        f"original_start_page_0_based={args.start_page}, "
                        f"original_start_page_1_based={args.start_page + 1}, "
                        f"used_pages={used_pages}, "
                        f"mineru_page_range={mineru_page_range}"
                    )

                    result = client.parse_agent_file(
                        subset_path,
                        language=args.language,
                        page_range=mineru_page_range,
                        enable_table=enable_table,
                        enable_formula=enable_formula,
                        is_ocr=args.enable_ocr,
                    )

                    log("识别成功")
                    break

                except MinerUError as exc:
                    last_exc = exc
                    log(f"识别失败: {exc}")

                    if not _is_size_limit_error(exc):
                        log("失败原因不是文件大小限制，停止重试")
                        raise

                    if used_pages == 1:
                        log("已经只截取 1 页但仍然超过限制，停止重试")
                        raise

                    next_pages = max(1, used_pages // 2)
                    log(
                        "检测到文件大小限制，减少识别页数后重试: "
                        f"current_pages={used_pages}, next_pages={next_pages}"
                    )
                    current_pages = next_pages

                finally:
                    if subset_path is not None:
                        try:
                            log(f"删除临时 PDF: {subset_path}")
                            subset_path.unlink(missing_ok=True)
                        except Exception as cleanup_exc:
                            log(f"删除临时 PDF 失败，忽略: {cleanup_exc}")
                        finally:
                            subset_path = None

            else:
                if last_exc is not None:
                    raise last_exc
                raise MinerUError("Unknown error: no result generated")

    except MinerUError as exc:
        raise SystemExit(f"MinerU request failed: {exc}") from exc

    finally:
        if subset_path is not None:
            try:
                log(f"清理残留临时 PDF: {subset_path}")
                subset_path.unlink(missing_ok=True)
            except Exception as cleanup_exc:
                log(f"清理残留临时 PDF 失败，忽略: {cleanup_exc}")

    output_path = Path(args.output_md)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result.markdown, encoding="utf-8")

    log(f"Saved markdown: {output_path}")
    log(f"MinerU source: {result.source}")
    log("任务结束")


if __name__ == "__main__":
    main()