# -*- coding: utf-8 -*-
"""
Gemini API 프롬프터
V-World 항공사진 + 뷰포인트 정보 → 실사 렌더링용 프롬프트 자동 생성
"""

import base64
import io
import google.generativeai as genai
from PIL import Image
from core.viewpoint import ViewPoint


RENDER_STYLE_PROMPTS = {
    "Photorealistic": "photorealistic architectural visualization, 8K ultra-detailed, physically-based rendering, ray traced lighting, professional architectural photography",
    "Architectural Sketch": "architectural line drawing sketch, hand-drawn style, pen and ink, monochrome with subtle watercolor wash, professional architectural illustration",
    "Watercolor": "architectural watercolor rendering, loose painterly style, soft washes, warm atmosphere, professional architectural art",
    "Night View": "nighttime architectural visualization, city lights, ambient urban glow, long exposure photography style, dramatic lighting",
}


class GeminiPrompter:
    """
    Gemini Vision API를 사용하여
    항공사진과 건물 정보를 분석하고
    NanoBanana용 실사 렌더링 프롬프트를 생성
    """
    
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel("gemini-1.5-flash")
        self.vision_model = genai.GenerativeModel("gemini-1.5-flash")
    
    def _image_to_base64(self, img: Image.Image) -> str:
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        return base64.b64encode(buffer.getvalue()).decode()
    
    def _image_to_part(self, img: Image.Image):
        """Gemini API용 이미지 파트 생성"""
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        buffer.seek(0)
        return {
            "mime_type": "image/jpeg",
            "data": base64.b64encode(buffer.read()).decode()
        }
    
    # ──────────────────────────────────────────────
    # 주변 환경 분석
    # ──────────────────────────────────────────────
    def analyze_surroundings(
        self, 
        aerial_image: Image.Image,
        direction: str,
        nearby_buildings: list = None
    ) -> dict:
        """
        항공사진을 분석하여 주변 환경 특성 파악
        """
        buildings_info = ""
        if nearby_buildings:
            buildings_info = f"\n주변 건물 정보:\n"
            for b in nearby_buildings[:5]:
                buildings_info += f"- {b.get('name', '건물')}: {b.get('floors', '?')}층, 높이 {b.get('height', '?')}m\n"
        
        prompt = f"""
이 항공사진은 한국의 건축 대상지 주변({direction}쪽 방향)입니다.
{buildings_info}

다음을 분석하고 JSON 형식으로 답하세요:
1. surrounding_type: 주변 환경 유형 (도심_고밀도/도심_중밀도/주거지/상업지/혼합/자연)
2. dominant_buildings: 주요 건물 유형 (아파트단지/오피스/상가/주택/공원녹지 등)
3. skyline: 스카이라인 특성 (균일한/불규칙한/낮은/높은)
4. natural_elements: 자연 요소 (산/강/공원/없음)
5. urban_density: 도시 밀도 1-10 (10이 가장 높음)
6. key_landmarks: 눈에 띄는 랜드마크나 특징 (없으면 빈 리스트)
7. atmosphere: 전반적인 분위기 (번화가/조용한주거지/비즈니스디스트릭트/혼합)
8. view_obstacles: 시야 방해 요소 (고층건물/전선/없음 등)

JSON만 반환하세요.
"""
        
        try:
            img_part = self._image_to_part(aerial_image)
            response = self.vision_model.generate_content([
                {"role": "user", "parts": [
                    {"inline_data": img_part},
                    {"text": prompt}
                ]}
            ])
            
            text = response.text.strip()
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()
            
            import json
            return json.loads(text)
        
        except Exception as e:
            print(f"환경 분석 실패: {e}")
            return {
                "surrounding_type": "도심_중밀도",
                "dominant_buildings": "혼합",
                "skyline": "불규칙한",
                "natural_elements": "없음",
                "urban_density": 6,
                "key_landmarks": [],
                "atmosphere": "혼합",
                "view_obstacles": "일반 건물",
            }
    
    # ──────────────────────────────────────────────
    # 핵심: 렌더링 프롬프트 생성
    # ──────────────────────────────────────────────
    def generate_view_prompt(
        self,
        viewpoint: ViewPoint,
        aerial_image: Image.Image,
        building_use: str,
        render_style: str = "Photorealistic",
        analysis: dict = None
    ) -> dict:
        """
        특정 층, 특정 방향의 뷰에 대한
        NanoBanana/이미지 생성 AI용 상세 프롬프트 생성
        """
        if analysis is None:
            analysis = self.analyze_surroundings(aerial_image, viewpoint.direction)
        
        style_base = RENDER_STYLE_PROMPTS.get(render_style, RENDER_STYLE_PROMPTS["Photorealistic"])
        
        # 층별 뷰 특성
        floor = viewpoint.floor
        eye_height = viewpoint.eye_height_m
        sky_ratio_pct = viewpoint.context.get("sky_ratio_pct", 50)
        view_type = viewpoint.context.get("view_type", "mid_level")
        
        # 방향별 한국어 → 영어
        direction_en = {
            "북": "north", "남": "south", "동": "east", "서": "west",
            "북동": "northeast", "북서": "northwest", "남동": "southeast", "남서": "southwest"
        }.get(viewpoint.direction, "north")
        
        # 건물 용도별 특성
        use_atmosphere = {
            "업무시설 (오피스)": "modern corporate office environment, professional atmosphere",
            "공동주택 (아파트)": "residential apartment complex, home feeling",
            "근린생활시설": "mixed-use neighborhood, street-level retail",
            "숙박시설 (호텔)": "luxury hotel interior view, premium finishes",
            "판매시설": "commercial retail space, vibrant urban energy",
            "복합용도": "mixed-use urban development, dynamic cityscape",
        }.get(building_use, "modern building")
        
        surrounding_type = analysis.get("surrounding_type", "도심_중밀도")
        density_map = {
            "도심_고밀도": "dense urban core, packed cityscape, glass and steel towers",
            "도심_중밀도": "mid-density urban neighborhood, varied building heights",
            "주거지": "residential neighborhood, apartment complexes, tree-lined streets",
            "상업지": "commercial district, retail signage, busy streetscape",
            "혼합": "mixed urban fabric, variety of building types and heights",
            "자연": "natural landscape visible, greenery, mountains or water",
        }
        
        landmarks = analysis.get("key_landmarks", [])
        landmark_str = ", ".join(landmarks) if landmarks else "typical Korean urban fabric"
        
        natural = analysis.get("natural_elements", "없음")
        natural_str = f"with {natural} visible in distance" if natural != "없음" else ""
        
        # 시간대별 조명 (기본: 골든아워)
        lighting = "golden hour afternoon light, warm directional sunlight, soft shadows"
        if render_style == "Night View":
            lighting = "night time, city lights illuminating the scene, ambient urban glow, blue hour"
        
        # 층별 시점 설명
        if floor <= 3:
            height_desc = f"street level view from {floor}st floor, eye level {eye_height:.1f}m above ground, surrounded by buildings, pedestrian perspective"
        elif floor <= 10:
            height_desc = f"mid-rise view from {floor}th floor window, {eye_height:.1f}m above ground, looking over rooftops of low-rise buildings nearby"
        elif floor <= 20:
            height_desc = f"high-rise view from {floor}th floor window, {eye_height:.1f}m above ground, cityscape panorama begins, horizon visible"
        else:
            height_desc = f"skyscraper view from {floor}th floor window, {eye_height:.1f}m above ground, sweeping panoramic cityscape, far horizon, sky dominant"

        # ── 영문 메인 프롬프트: 창문 밖을 바라보는 1인칭 시점 ──
        english_prompt = f"""
{style_base},
first-person perspective view looking OUT through a window facing {direction_en},
{height_desc},
the viewer is INSIDE the building looking outside at the city,
{density_map.get(surrounding_type, "urban cityscape")} visible outside,
{landmark_str} {natural_str},
sky occupies approximately {sky_ratio_pct}% of the upper frame,
Korean urban cityscape Seoul, realistic city buildings and streets visible outside,
window frame may be slightly visible at edges,
{lighting},
wide angle lens, sharp focus throughout, professional architectural photography,
NOT a top-down aerial view, NOT a bird eye view, HORIZONTAL perspective eye level shot looking outward
""".strip().replace("\n", " ")
        
        # 네거티브 프롬프트
        negative_prompt = "blurry, distorted, low quality, cartoon, anime, painting (unless specified), people, cars in foreground, text, watermark, overexposed, underexposed"
        
        # ── 한국어 설명 (사용자용) ──
        korean_description = f"""
[{floor}층 {viewpoint.direction}쪽 뷰]
- 눈높이: 지면에서 {eye_height:.1f}m
- 주변 환경: {surrounding_type}
- 하늘 비율: 약 {sky_ratio_pct}%
- 뷰 특성: {', '.join(viewpoint.context.get('descriptions', []))}
- 방향 특이사항: {viewpoint.context.get('direction_note', '')}
""".strip()
        
        return {
            "floor": floor,
            "direction": viewpoint.direction,
            "eye_height_m": eye_height,
            "english_prompt": english_prompt,
            "negative_prompt": negative_prompt,
            "korean_description": korean_description,
            "analysis": analysis,
            "render_style": render_style,
        }
    
    # ──────────────────────────────────────────────
    # 전체 층 × 방향 프롬프트 배치 생성
    # ──────────────────────────────────────────────
    def generate_all_prompts(
        self,
        viewpoints: dict,
        directional_images: dict,
        building_use: str,
        render_style: str = "Photorealistic",
        nearby_buildings: list = None,
        floor_screenshots: dict = None,
    ) -> dict:
        """
        {floor: {direction: ViewPoint}} 딕셔너리를 받아
        {floor: {direction: prompt_data}} 딕셔너리 반환
        floor_screenshots: {floor: {direction: PIL.Image}} - V-World 3D 스크린샷
        """
        results = {}

        # 방향별 환경 분석 (첫 번째 층 이미지 기준)
        analyses = {}
        for direction, img in directional_images.items():
            if img:
                print(f"  [분석] {direction}쪽 환경 분석 중...")
                analyses[direction] = self.analyze_surroundings(img, direction, nearby_buildings)
            else:
                analyses[direction] = {}

        # 층별 프롬프트 생성
        for floor, dir_viewpoints in viewpoints.items():
            results[floor] = {}

            for direction, viewpoint in dir_viewpoints.items():
                print(f"  [생성] {floor}층 {direction}쪽 프롬프트 생성 중...")

                # 해당 층의 3D 스크린샷 우선 사용
                if floor_screenshots and floor in floor_screenshots:
                    aerial_img = floor_screenshots[floor].get(direction)
                else:
                    aerial_img = directional_images.get(direction)

                analysis = analyses.get(direction, {})

                prompt_data = self.generate_view_prompt(
                    viewpoint=viewpoint,
                    aerial_image=aerial_img,
                    building_use=building_use,
                    render_style=render_style,
                    analysis=analysis
                )

                results[floor][direction] = prompt_data

        return results
