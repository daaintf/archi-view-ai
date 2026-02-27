# -*- coding: utf-8 -*-
"""
V-World API 클라이언트
항공사진 타일 및 3D 지도 데이터 수집
https://www.vworld.kr/dev/v4dv_2DMapTile_s001.do
"""

import requests
import math
import io
from PIL import Image


class VWorldClient:
    BASE_URL = "https://api.vworld.kr/req"
    WMTS_URL = "https://api.vworld.kr/req/wmts/1.0.0"
    
    # V-World 레이어 종류
    LAYERS = {
        "satellite": "Satellite",    # 항공사진
        "hybrid": "Hybrid",          # 항공사진 + 레이블
        "base": "Base",              # 기본 지도
        "midnight": "midnight",      # 야간 지도
    }
    
    def __init__(self, api_key: str):
        self.api_key = api_key
    
    # ──────────────────────────────────────────────
    # 주소 → 좌표 변환 (V-World Geocoder)
    # ──────────────────────────────────────────────
    def geocode(self, address: str) -> dict:
        """주소를 위경도로 변환"""
        url = f"{self.BASE_URL}/address"
        params = {
            "service": "address",
            "request": "getcoord",
            "version": "2.0",
            "crs": "epsg:4326",
            "address": address,
            "refine": True,
            "simple": False,
            "format": "json",
            "type": "road",
            "key": self.api_key,
        }
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("response", {}).get("status") == "OK":
            point = data["response"]["result"]["point"]
            return {
                "lat": float(point["y"]),
                "lng": float(point["x"]),
                "address": data["response"]["result"].get("text", address)
            }
        raise ValueError(f"주소 변환 실패: {address}")
    
    # ──────────────────────────────────────────────
    # 위경도 → 타일 좌표 변환
    # ──────────────────────────────────────────────
    def _lat_lng_to_tile(self, lat: float, lng: float, zoom: int) -> tuple:
        """위경도를 XYZ 타일 좌표로 변환"""
        n = 2 ** zoom
        x_tile = int((lng + 180.0) / 360.0 * n)
        y_tile = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
        return x_tile, y_tile
    
    def _tile_to_lat_lng(self, x: int, y: int, zoom: int) -> tuple:
        """타일 좌표를 위경도로 변환 (타일의 북서쪽 꼭짓점)"""
        n = 2 ** zoom
        lng = x / n * 360.0 - 180.0
        lat_rad = math.atan(math.sinh(math.pi * (1 - 2 * y / n)))
        lat = math.degrees(lat_rad)
        return lat, lng
    
    # ──────────────────────────────────────────────
    # 단일 타일 이미지 가져오기
    # ──────────────────────────────────────────────
    def get_tile(self, x: int, y: int, zoom: int, layer: str = "Satellite") -> Image.Image:
        """V-World WMTS에서 타일 이미지 가져오기"""
        url = f"{self.WMTS_URL}/{self.api_key}/{layer}/{zoom}/{y}/{x}.jpeg"
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        return Image.open(io.BytesIO(resp.content))
    
    # ──────────────────────────────────────────────
    # 주변 영역 항공사진 타일 모자이크 생성
    # ──────────────────────────────────────────────
    def get_aerial_mosaic(
        self, 
        lat: float, 
        lng: float, 
        zoom: int = 18,
        tile_radius: int = 1,  # 중심 타일 기준 주변 N타일
        layer: str = "Satellite"
    ) -> Image.Image:
        """
        중심 좌표 주변의 항공사진 모자이크 생성
        tile_radius=1 → 3x3 타일 = 약 300m x 300m (zoom=18)
        tile_radius=2 → 5x5 타일 = 약 500m x 500m
        """
        cx, cy = self._lat_lng_to_tile(lat, lng, zoom)
        
        tile_size = 256  # V-World 기본 타일 크기
        grid_size = tile_radius * 2 + 1
        mosaic = Image.new("RGB", (tile_size * grid_size, tile_size * grid_size))
        
        errors = []
        for dy in range(-tile_radius, tile_radius + 1):
            for dx in range(-tile_radius, tile_radius + 1):
                tx = cx + dx
                ty = cy + dy
                
                px = (dx + tile_radius) * tile_size
                py = (dy + tile_radius) * tile_size
                
                try:
                    tile_img = self.get_tile(tx, ty, zoom, layer)
                    mosaic.paste(tile_img, (px, py))
                except Exception as e:
                    errors.append(f"타일 ({tx},{ty}) 실패: {e}")
                    # 실패 타일은 회색으로 채움
                    placeholder = Image.new("RGB", (tile_size, tile_size), (50, 50, 55))
                    mosaic.paste(placeholder, (px, py))
        
        if errors:
            print(f"⚠️ 일부 타일 실패: {errors}")
        
        # 중심에 대상지 마킹 (빨간 점)
        mosaic = self._mark_center(mosaic, grid_size * tile_size // 2, grid_size * tile_size // 2)
        
        return mosaic
    
    def _mark_center(self, img: Image.Image, cx: int, cy: int, radius: int = 8) -> Image.Image:
        """이미지 중심에 마킹"""
        from PIL import ImageDraw
        draw = ImageDraw.Draw(img)
        draw.ellipse(
            [cx - radius, cy - radius, cx + radius, cy + radius],
            outline=(200, 255, 87),
            width=3
        )
        draw.ellipse(
            [cx - 3, cy - 3, cx + 3, cy + 3],
            fill=(200, 255, 87)
        )
        return img
    
    # ──────────────────────────────────────────────
    # 방향별 뷰 영역 크롭
    # ──────────────────────────────────────────────
    def get_directional_crop(
        self, 
        mosaic: Image.Image, 
        direction: str
    ) -> Image.Image:
        """
        방향에 따라 모자이크 이미지를 크롭하여 해당 방향의 뷰 영역 반환
        (실제 건물에서 각 방향을 바라봤을 때 보이는 주변 컨텍스트)
        """
        w, h = mosaic.size
        cx, cy = w // 2, h // 2
        
        # 각 방향별 뷰 영역 (건물에서 바라보는 방향의 전경)
        crop_regions = {
            "북":  (cx - w//4, 0,      cx + w//4, cy),
            "남":  (cx - w//4, cy,     cx + w//4, h),
            "동":  (cx,        cy - h//4, w,       cy + h//4),
            "서":  (0,         cy - h//4, cx,      cy + h//4),
            "북동": (cx,       0,       w,          cy),
            "북서": (0,        0,       cx,         cy),
            "남동": (cx,       cy,      w,          h),
            "남서": (0,        cy,      cx,         h),
        }
        
        region = crop_regions.get(direction, (0, 0, w, h))
        cropped = mosaic.crop(region)
        
        # 일관된 크기로 리사이즈
        return cropped.resize((512, 512), Image.LANCZOS)
    
    # ──────────────────────────────────────────────
    # 주변 건물 정보 (3D API)
    # ──────────────────────────────────────────────
    def get_nearby_buildings(self, lat: float, lng: float, radius: int = 200) -> list:
        """
        V-World 3D API로 주변 건물 높이 정보 수집
        (WFS - Web Feature Service)
        """
        # 검색 바운딩 박스 계산 (위경도 기준 약 radius미터)
        lat_delta = radius / 111000
        lng_delta = radius / (111000 * math.cos(math.radians(lat)))
        
        bbox = f"{lng-lng_delta},{lat-lat_delta},{lng+lng_delta},{lat+lat_delta}"
        
        url = f"{self.BASE_URL}/wfs"
        params = {
            "key": self.api_key,
            "domain": "",
            "service": "WFS",
            "version": "2.0.0",
            "request": "GetFeature",
            "typename": "lt_c_ubuilding",  # 도시건물 레이어
            "bbox": bbox,
            "srsname": "EPSG:4326",
            "output": "application/json",
            "maxfeatures": 50,
        }
        
        try:
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            
            buildings = []
            for feature in data.get("features", []):
                props = feature.get("properties", {})
                buildings.append({
                    "name": props.get("bld_nm", "건물"),
                    "floors": int(props.get("grnd_flr", 0) or 0),
                    "height": float(props.get("bld_hgt", 0) or 0),
                    "use": props.get("bld_use_cd", ""),
                })
            return buildings
        
        except Exception as e:
            print(f"건물 정보 수집 실패: {e}")
            return []
    
    # ──────────────────────────────────────────────
    # 편의 메서드: 전체 대상지 데이터 한번에
    # ──────────────────────────────────────────────
    def fetch_site_data(
        self, 
        lat: float, 
        lng: float, 
        directions: list,
        zoom: int = 18
    ) -> dict:
        """대상지 전체 데이터 수집"""
        print(f"[V-World] 데이터 수집 중... ({lat:.4f}, {lng:.4f})")
        
        # 항공사진 모자이크
        mosaic = self.get_aerial_mosaic(lat, lng, zoom=zoom, tile_radius=2)
        
        # 방향별 크롭
        directional_images = {}
        for direction in directions:
            directional_images[direction] = self.get_directional_crop(mosaic, direction)
        
        # 주변 건물 정보
        nearby_buildings = self.get_nearby_buildings(lat, lng)
        
        return {
            "mosaic": mosaic,
            "directional_images": directional_images,
            "nearby_buildings": nearby_buildings,
            "lat": lat,
            "lng": lng,
        }
