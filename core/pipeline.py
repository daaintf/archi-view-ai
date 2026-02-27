# -*- coding: utf-8 -*-
"""
메인 파이프라인 오케스트레이터
V-World → 뷰포인트 → Gemini → NanoBanana 전체 흐름 관리
"""

from core.vworld import VWorldClient
from core.vworld_3d import VWorld3DCapture
from core.viewpoint import ViewpointCalculator
from core.gemini_prompter import GeminiPrompter
from core.nanobanana import NanoBananaClient
import io
import base64


def image_to_base64(img) -> str:
    """PIL Image → base64 문자열"""
    if img is None:
        return None
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=80)
    return base64.b64encode(buffer.getvalue()).decode()


def run_pipeline(
    lat: float,
    lng: float,
    address: str = None,
    total_floors: int = 20,
    floor_height: float = 3.2,
    building_use: str = "업무시설 (오피스)",
    directions: list = None,
    target_floors: list = None,
    render_style: str = "Photorealistic",
    vworld_key: str = "",
    gemini_key: str = "",
    nanobanana_key: str = "",
    step_callback=None,
) -> dict:
    """
    전체 파이프라인 실행
    
    Returns:
        {
            "lat": float,
            "lng": float,
            "address": str,
            "floors": {
                floor_num: {
                    "height_m": float,
                    "zone": str,
                    "views": {
                        direction: {
                            "prompt": str,
                            "negative_prompt": str,
                            "korean_description": str,
                            "aerial_image": Image or None,
                            "rendered_image": Image or None,
                        }
                    }
                }
            }
        }
    """
    
    if directions is None:
        directions = ["북", "동", "남", "서"]
    if target_floors is None:
        target_floors = [1, total_floors // 2, total_floors]
    
    def step(step_id, status, label):
        print(f"[{status.upper()}] {label}")
        if step_callback:
            step_callback(step_id, status, label)
    
    # ────────────────────────────────────────────
    # STEP 1: V-World 3D 스크린샷 캡처
    # ────────────────────────────────────────────
    step("step1", "running", "V-World 3D 스크린샷 캡처 중...")

    vworld = VWorldClient(vworld_key)

    # 주소 → 좌표 변환
    if address and (lat is None or lat == 37.5012):
        try:
            geocoded = vworld.geocode(address)
            lat = geocoded["lat"]
            lng = geocoded["lng"]
            print(f"[완료] 좌표 변환: {lat:.4f}, {lng:.4f}")
        except Exception as e:
            print(f"[오류] 주소 변환 실패, 기본 좌표 사용: {e}")

    # V-World 3D 층별 방향별 스크린샷 캡처
    capture = VWorld3DCapture(api_key=vworld_key, headless=True)
    floor_screenshots = capture.capture_all_floors(
        lat=lat,
        lng=lng,
        target_floors=target_floors,
        directions=directions,
        floor_height=floor_height,
    )

    # 첫 번째 층 이미지를 환경 분석용으로 사용
    first_floor = target_floors[0]
    directional_images = floor_screenshots.get(first_floor, {})

    site_data = {
        "directional_images": directional_images,
        "floor_screenshots": floor_screenshots,
        "nearby_buildings": [],
        "lat": lat,
        "lng": lng,
    }

    step("step1", "done", f"V-World 3D 캡처 완료 ({len(target_floors)}층 x {len(directions)}방향)")
    
    # ────────────────────────────────────────────
    # STEP 2: 층별 뷰포인트 계산
    # ────────────────────────────────────────────
    step("step2", "running", "층별 뷰포인트 계산 중...")
    
    calc = ViewpointCalculator(
        total_floors=total_floors,
        floor_height=floor_height,
    )
    
    viewpoints = calc.calculate_viewpoints(
        target_floors=target_floors,
        directions=directions,
        nearby_buildings=site_data.get("nearby_buildings", [])
    )
    
    step("step2", "done", f"뷰포인트 계산 완료 ({len(target_floors)}개 층 × {len(directions)}개 방향)")
    
    # ────────────────────────────────────────────
    # STEP 3: Gemini 프롬프트 생성
    # ────────────────────────────────────────────
    step("step3", "running", "Gemini로 렌더링 프롬프트 생성 중...")
    
    prompter = GeminiPrompter(gemini_key)
    
    prompt_results = prompter.generate_all_prompts(
        viewpoints=viewpoints,
        directional_images=site_data["directional_images"],
        floor_screenshots=site_data["floor_screenshots"],
        building_use=building_use,
        render_style=render_style,
        nearby_buildings=site_data.get("nearby_buildings", []),
    )
    
    step("step3", "done", "프롬프트 생성 완료")
    
    # ────────────────────────────────────────────
    # STEP 4: NanoBanana 렌더링
    # ────────────────────────────────────────────
    rendered_images = {}
    
    if nanobanana_key:
        step("step4", "running", "NanoBanana 렌더링 중...")
        nb = NanoBananaClient(nanobanana_key)
        
        for floor, dir_prompts in prompt_results.items():
            rendered_images[floor] = {}
            for direction, prompt_data in dir_prompts.items():
                img = nb.render(
                    prompt=prompt_data["english_prompt"],
                    negative_prompt=prompt_data["negative_prompt"],
                )
                rendered_images[floor][direction] = img
        
        step("step4", "done", "렌더링 완료")
    else:
        step("step4", "done", "NanoBanana 키 없음 - 프롬프트만 생성됨 (수동 렌더링 가능)")
    
    # ────────────────────────────────────────────
    # 결과 정리
    # ────────────────────────────────────────────
    result = {
        "lat": lat,
        "lng": lng,
        "address": address or f"{lat:.4f}, {lng:.4f}",
        "building_use": building_use,
        "total_floors": total_floors,
        "floor_height": floor_height,
        "floors": {}
    }
    
    for floor in target_floors:
        floor_summary = calc.get_floor_summary(floor)
        result["floors"][floor] = {
            "height_m": floor_summary["eye_height_m"],
            "zone": floor_summary["zone"],
            "views": {}
        }
        
        for direction in directions:
            prompt_data = prompt_results.get(floor, {}).get(direction, {})
            # 층별 실제 3D 스크린샷 사용
            aerial_img = site_data["floor_screenshots"].get(floor, {}).get(direction)
            rendered_img = rendered_images.get(floor, {}).get(direction)
            
            result["floors"][floor]["views"][direction] = {
                "prompt": prompt_data.get("english_prompt", ""),
                "negative_prompt": prompt_data.get("negative_prompt", ""),
                "korean_description": prompt_data.get("korean_description", ""),
                "analysis": prompt_data.get("analysis", {}),
                "aerial_image": aerial_img,
                "rendered_image": rendered_img,
            }
    
    return result


def export_to_json(result: dict) -> str:
    """결과를 JSON으로 직렬화 (이미지는 base64)"""
    import json
    import copy
    
    export = copy.deepcopy(result)
    
    for floor_data in export["floors"].values():
        for view_data in floor_data["views"].values():
            # PIL Image → base64
            if view_data.get("aerial_image"):
                view_data["aerial_image"] = image_to_base64(view_data["aerial_image"])
            if view_data.get("rendered_image"):
                view_data["rendered_image"] = image_to_base64(view_data["rendered_image"])
    
    return json.dumps(export, ensure_ascii=False, indent=2)
