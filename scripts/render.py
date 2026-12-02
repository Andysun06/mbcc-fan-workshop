"""Export a PNG through an existing MBCC workshop's browser interface."""

import argparse
import base64
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import math
from pathlib import Path
import re
import shutil
from threading import Thread
from urllib.parse import urlsplit

from PIL import Image, ImageOps
from playwright.sync_api import Error as BrowserError, sync_playwright


SITES = {
    "preview": "https://mbcc-preview.pages.dev",
    "profile": "https://mbcc-character-profile.pages.dev",
    "reconstruction": "https://mbcc-reconstruction.pages.dev",
    "archive": "https://mbcc-archive.pages.dev",
}

META = {
    "preview": ("cv", "profession", "faction"),
    "profile": ("height",),
    "reconstruction": ("titleCn", "titleEn"),
    "archive": ("gender", "birthplace", "birthday", "height", "camp", "ability", "event"),
}

EXTRA = {
    "preview": ("trait", "mania", "dossier", "skills", "attackRange", "danger", "shackleTitle", "shackleDesc"),
    "profile": ("entries", "pageHeight"),
    "reconstruction": ("stages",),
    "archive": ("entries", "pageHeight", "entryAccent"),
}

FACTIONS = frozenset("靡音 不朽 异质 怠惰 愤怒 戾刃 执迷 无厌 无界 暗潮 混沌 破坏 禁域 背离 荒竭 谵妄".split())
DANGER = {
    "狂": ("#d8a848", "EXTREMELY DANGEROUS"),
    "危": ("#a56fd8", "HIGHLY DANGEROUS"),
    "普": ("#5b9bd5", "MODERATE DANGER"),
    "": ("#d8a848", ""),
}


def fields(value, allowed, label):
    if not isinstance(value, dict) or value.keys() - set(allowed):
        raise ValueError(f"{label} 包含未支持的字段，或格式有误")
    return value


def line(value, limit, label):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"{label} 必须是至多 {limit} 字的文本")
    return value.strip()


def number(value, low, high, label):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label} 必须在 {low}–{high} 之间")
    return value


def items(value, limit, label):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f"{label} 必须是至多 {limit} 项的数组")
    return value


def color_value(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"{label} 需要六位十六进制颜色")
    return value.lower()


def make_grid(value):
    rows = items(value, 5, "attackRange")
    if not rows or not all(isinstance(row, str) and re.fullmatch(r"[.#@]{1,7}", row) for row in rows):
        raise ValueError("attackRange 的每行须由 . # @ 组成，最长 7 格")
    width = len(rows[0])
    cells = "".join(rows)
    if any(len(row) != width for row in rows) or cells.count("@") > 1:
        raise ValueError("attackRange 的行宽须一致，且至多一个 @ 站位标记")
    return {"rows": len(rows), "cols": width, "cells": [int(ch != ".") for ch in cells], "marker": cells.find("@")}


def make_entries(spec, workshop):
    result = []
    allowed = ("title", "body", "redacted") if workshop == "archive" else ("title", "body")
    default = [{"title": "档案", "body": ""}]
    for i, entry in enumerate(items(spec.get("entries", default), 8, "entries") or default):
        fields(entry, allowed, "档案条目")
        hidden = entry.get("redacted", False)
        if type(hidden) is not bool:
            raise ValueError("redacted 必须是布尔值")
        result.append({
            "id": f"entry_{i}",
            "title": line(entry.get("title", ""), 25, "title"),
            "body": "" if hidden else line(entry.get("body", ""), 600, "body"),
            "redacted": hidden,
        })
    return result


def make_skill(item, index, workshop, color="gold"):
    allowed = ("name", "tag", "desc") if workshop == "preview" else ("name", "desc", "cost")
    fields(item, allowed, "技能")
    skill = {
        "id": f"skill_{index}",
        "name": line(item.get("name", ""), 32, "技能名称"),
        "desc": line(item.get("desc", ""), 600, "技能描述"),
    }
    if not skill["name"]:
        raise ValueError("请输入技能名称")
    if workshop == "preview":
        skill["tag"] = line(item.get("tag", ""), 12, "技能类型")
        skill["range"] = {"enabled": False}
    else:
        cost = item.get("cost")
        skill.update(color=color, costShow=cost is not None, costText="")
        if cost is not None:
            skill["costText"] = f"cost {number(cost, 0, 999, 'cost')}"
    return skill


def make_project(spec, portrait):
    if not isinstance(spec, dict) or not isinstance(spec.get("workshop"), str):
        raise ValueError("请选择 workshop")
    workshop = spec["workshop"]
    if workshop not in SITES:
        raise ValueError("未知的 workshop")
    common = ("workshop", "name", "nameEn", "code", "accent", "scale", "art")
    fields(spec, (*common, *META[workshop], *EXTRA[workshop]), "制作参数")
    name = line(spec.get("name", ""), 24, "name")
    if not name:
        raise ValueError("请输入角色名 name")
    scale = number(spec.get("scale", 1), 1, 2, "scale")
    if scale not in (1, 1.5, 2):
        raise ValueError("scale 可选 1、1.5 或 2")

    meta = {key: line(spec.get(key, ""), 100, key) for key in ("nameEn", "code", *META[workshop])}
    meta["name"] = name
    state = {"meta": meta, "layout": {}, "images": {"portrait": portrait}}
    accent = spec.get("accent")
    if accent is not None:
        accent = color_value(accent, "accent")
        state["accent"] = accent
        if workshop == "profile":
            state["colors"] = {"title": accent, "badge": accent}
        if workshop == "archive":
            state["entryAccent"] = accent

    art = fields(spec.get("art", {}), ("x", "y", "scale"), "art")
    prefix = {"preview": "art", "archive": "heroArt"}.get(workshop, "portrait")
    for key in art:
        limits = (0.25, 3) if key == "scale" else (-2000, 2000)
        state["layout"][prefix + key.capitalize()] = number(art[key], *limits, f"art.{key}")

    if workshop == "preview":
        danger = line(spec.get("danger", ""), 1, "danger")
        if danger not in DANGER:
            raise ValueError("danger 可选狂、危、普")
        danger_color, banner = DANGER[danger]
        meta.update(danger=danger, dangerColor=danger_color, banner=banner, archiveTag="")
        state["attackRange"] = make_grid(spec.get("attackRange", ["....", "....", "...."]))
        state["intro"] = {key: line(spec.get(key, ""), 600, key) for key in ("trait", "mania", "dossier")}
        state["intro"]["dossierEnabled"] = bool(state["intro"]["dossier"])
        state["skills"] = [
            make_skill(item, i, workshop)
            for i, item in enumerate(items(spec.get("skills", []), 8, "skills"))
        ]
        state["shackle"] = {"title": line(spec.get("shackleTitle", ""), 32, "shackleTitle"),
                           "desc": line(spec.get("shackleDesc", ""), 600, "shackleDesc")}
    elif workshop == "reconstruction":
        if meta["titleCn"] or meta["titleEn"]:
            state["layout"]["officialPlate"] = False
        meta["titleCn"] = meta["titleCn"] or "极域重构"
        meta["titleEn"] = meta["titleEn"] or "ASCENSION"
        stages = items(spec.get("stages", []), 4, "stages")
        state["stages"] = []
        for i, color in enumerate(("purple", "gold", "red", "gold")):
            stage = fields(stages[i], ("skills",), "重构阶段") if i < len(stages) else {}
            skills = items(stage.get("skills", []), 4, "阶段技能")
            state["stages"].append({
                "id": f"stage_{i}",
                "color": color,
                "skills": [make_skill(item, f"{i}_{j}", workshop, color) for j, item in enumerate(skills)],
            })
    else:
        state["entries"] = make_entries(spec, workshop)
        if "pageHeight" in spec:
            low = 2600 if workshop == "archive" else 1600
            state["layout"]["pageHeight"] = round(number(spec["pageHeight"], low, 6500, "pageHeight"))
        if workshop == "archive":
            state["meta"]["showWatermark"] = False
            if "entryAccent" in spec:
                state["entryAccent"] = color_value(spec["entryAccent"], "entryAccent")
            camp = state["meta"]["camp"]
            state["emblem"] = {"source": "faction", "faction": camp} if camp in FACTIONS else {
                "source": "builtin",
                "showText": False,
            }
        else:
            state.update(version=15, footer={"showCustomMark": True, "customMark": "玩家二创 · 非官方"})

    project = {"app": f"mbcc-{workshop}-maker", "state": state}
    return workshop, name, scale, json.dumps(project, ensure_ascii=False).encode("utf-8")


def raster_portrait(path):
    if path.stat().st_size > 25 * 1024 * 1024:
        raise ValueError("立绘文件请控制在 25 MB 以内")
    with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as image:
        if image.width * image.height > 32_000_000:
            raise ValueError("立绘分辨率请控制在 3200 万像素以内")
        portrait = ImageOps.exif_transpose(image).convert("RGBA")
        portrait.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
        with BytesIO() as buffer:
            portrait.save(buffer, format="PNG")
            return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


class WorkshopFiles(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def workshop_url(workshop, platform_root):
    if platform_root is None:
        yield SITES[workshop]
        return
    directory = platform_root / "apps" / workshop / "deploy"
    if not (directory / "index.html").is_file():
        raise ValueError(f"找不到工坊构建产物 {directory / 'index.html'}")
    handler = partial(WorkshopFiles, directory=str(directory))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def open_workshop(browser, site, **context_options):
    context = browser.new_context(accept_downloads=True, service_workers="block", **context_options)
    expected = urlsplit(site)

    def filter_request(route):
        request = route.request
        url = urlsplit(request.url)
        if (
            (url.scheme, url.netloc) == (expected.scheme, expected.netloc)
            and request.method in ("GET", "HEAD")
            and not url.path.startswith("/api/")
        ):
            route.continue_()
        else:
            route.abort()

    context.route("**/*", filter_request)
    context.route_web_socket("**/*", lambda socket: socket.close())
    return context


def import_project(page, project, name, button=None):
    if button is None:
        button = page.locator('.appbar-actions [data-act="import-json"]')
    page.locator("#poster > *").first.wait_for(state="attached")
    with page.expect_file_chooser() as chooser:
        button.click()
    chooser.value.set_files({"name": "mbcc-project.json", "mimeType": "application/json", "buffer": project})
    page.get_by_text("工程已导入", exact=True).wait_for()
    page.get_by_text(name, exact=True).and_(page.locator("#poster *")).first.wait_for(state="attached")


def render_png(workshop, name, scale, project, output, platform_root):
    with workshop_url(workshop, platform_root) as site, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = open_workshop(browser, site, viewport={"width": 1440, "height": 1000})
        try:
            page = context.new_page()
            page.goto(f"{site}/?share=1", wait_until="domcontentloaded", timeout=25_000)
            import_project(page, project, name)
            page.locator("[data-export-scale]").select_option(f"{scale:g}", force=True)
            with page.expect_download(timeout=90_000) as download:
                page.locator('.appbar-actions [data-act="export-png"]').click()
            temporary = download.value.path()
            with Image.open(temporary, formats=("PNG",)) as png:
                size = png.size
                png.verify()
            with temporary.open("rb") as source, output.open("xb") as target:
                shutil.copyfileobj(source, target)
            return size
        finally:
            context.close()
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--portrait", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--project", type=Path)
    parser.add_argument("--platform-root", type=Path)
    args = parser.parse_args()
    outputs = [(args.output, ".png")]
    if args.project:
        outputs.append((args.project, ".json"))
    for path, suffix in outputs:
        if path.suffix.lower() != suffix or path.exists() or not path.parent.is_dir():
            parser.error(f"输出应指向已存在目录中的新 {suffix} 文件 {path}")

    try:
        if args.spec.stat().st_size > 100_000:
            raise ValueError("制作参数 JSON 大小超过 100 KB")
        spec = json.loads(args.spec.read_text(encoding="utf-8-sig"))
        workshop, name, scale, project = make_project(spec, raster_portrait(args.portrait))
        width, height = render_png(workshop, name, scale, project, args.output, args.platform_root)
        if args.project:
            with args.project.open("xb") as file:
                file.write(project)
    except (OSError, ValueError, RuntimeError, BrowserError) as error:
        parser.exit(1, f"制作失败：{error}\n")
    print(json.dumps({"png": str(args.output.resolve()), "width": width, "height": height}, ensure_ascii=False))


if __name__ == "__main__":
    main()
