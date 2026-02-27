# -*- coding: utf-8 -*-
"""세션 상태 + 렌더링 헬퍼"""
import os, re
from datetime import datetime

def parse_scene_label(filename):
    """파일명에서 층수/방향 파싱. 예: '10층_북쪽_20250225_143020.jpg'"""
    base = os.path.splitext(filename)[0]
    parts = base.split("_")
    floor, direction = None, None
    for p in parts:
        m = re.match(r"(\d+)층", p)
        if m: floor = int(m.group(1))
        if p in ["북","동","남","서","북동","남동","북서","남서","뷰","north","east","south","west"]:
            direction = p
    return floor, direction

def render_scene(capture_path, floor, direction, total_floors, floor_height,
                 building_use, render_style, gemini_key, nano_key, render_dir):
    from core.gemini_prompter import GeminiPrompter
    from core.nanobanana import NanoBananaClient
    from core.viewpoint import ViewpointCalculator
    from PIL import Image

    img = Image.open(capture_path)
    calc = ViewpointCalculator(total_floors=total_floors, floor_height=floor_height)

    floor = floor or (total_floors // 2)
    direction = direction or "북"

    vp = calc.calculate_viewpoints([floor], [direction])[floor][direction]
    prompter = GeminiPrompter(gemini_key)
    prompt_data = prompter.generate_view_prompt(
        viewpoint=vp, aerial_image=img,
        building_use=building_use, render_style=render_style
    )

    nb = NanoBananaClient(nano_key)
    result_img = nb.render(
        prompt=prompt_data["english_prompt"],
        negative_prompt=prompt_data["negative_prompt"],
    )

    if result_img:
        base = os.path.splitext(os.path.basename(capture_path))[0]
        out_path = os.path.join(render_dir, f"render_{base}.jpg")
        result_img.save(out_path, "JPEG", quality=95)
        return result_img, out_path, prompt_data["english_prompt"]

    return None, None, prompt_data["english_prompt"]
