"""
층별 뷰포인트 계산기
건물 설계 정보를 기반으로 각 층에서의 시야 파라미터 계산
"""

import math
from dataclasses import dataclass, field
from typing import List, Dict


@dataclass
class ViewPoint:
    floor: int
    height_m: float
    eye_height_m: float
    direction: str
    azimuth_deg: float
    horizon_angle_deg: float
    fov_horizontal_deg: float
    fov_vertical_deg: float
    view_distance_m: float
    sky_ratio: float
    context: dict = field(default_factory=dict)


DIRECTION_AZIMUTH = {
    "북": 0, "북동": 45, "동": 90, "남동": 135,
    "남": 180, "남서": 225, "서": 270, "북서": 315,
}


class ViewpointCalculator:
    def __init__(self, total_floors, floor_height=3.2, ground_floor_height=4.5, eye_height_in_floor=1.5):
        self.total_floors = total_floors
        self.floor_height = floor_height
        self.ground_floor_height = ground_floor_height
        self.eye_height_in_floor = eye_height_in_floor

    def get_floor_elevation(self, floor):
        if floor == 1:
            return 0.0
        return self.ground_floor_height + (floor - 2) * self.floor_height

    def get_eye_height(self, floor):
        return self.get_floor_elevation(floor) + self.eye_height_in_floor

    def calculate_sky_ratio(self, eye_height, nearby_buildings=None):
        if not nearby_buildings:
            avg_surrounding_height = 30.0
        else:
            heights = [b.get("height", 15) for b in nearby_buildings if b.get("height", 0) > 0]
            avg_surrounding_height = sum(heights) / len(heights) if heights else 30.0

        if eye_height >= avg_surrounding_height:
            ratio = min(0.95, 0.5 + (eye_height - avg_surrounding_height) / avg_surrounding_height * 0.4)
        else:
            ratio = max(0.1, eye_height / avg_surrounding_height * 0.5)
        return round(ratio, 2)

    def get_view_quality_description(self, viewpoint):
        floor = viewpoint.floor
        sky = viewpoint.sky_ratio

        if floor <= 3:
            descriptions = ["가로 레벨 뷰 - 보행자 시선과 유사"]
            view_type = "street_level"
        elif floor <= 10:
            descriptions = ["중층 뷰 - 주변 건물과 비슷한 눈높이"]
            view_type = "mid_level"
        elif floor <= 20:
            descriptions = ["고층 뷰 - 도시 전경 시작"]
            view_type = "high_level"
        else:
            descriptions = ["초고층 뷰 - 파노라믹 조망"]
            view_type = "panoramic"

        if sky > 0.7:
            descriptions.append("넓게 열린 하늘, 개방감 탁월")
        elif sky > 0.4:
            descriptions.append("적절한 개방감, 균형 잡힌 뷰")
        else:
            descriptions.append("주변 건물에 둘러싸인 도심 뷰")

        direction_notes = {
            "북": "주로 산/구릉지 조망 가능 (북한산, 북악산 등)",
            "남": "도심 방향, 남산 조망 가능",
            "동": "동쪽 산지 또는 도심",
            "서": "서해 방향, 노을 조망",
            "북동": "도봉산, 수락산 방향",
            "북서": "북한산, 은평 방향",
            "남동": "강남 방향",
            "남서": "영등포, 여의도 방향",
        }

        return {
            "view_type": view_type,
            "descriptions": descriptions,
            "direction_note": direction_notes.get(viewpoint.direction, ""),
            "height_m": viewpoint.height_m,
            "sky_ratio_pct": int(sky * 100),
        }

    def calculate_viewpoints(self, target_floors, directions, nearby_buildings=None):
        result = {}
        for floor in target_floors:
            floor_elev = self.get_floor_elevation(floor)
            eye_height = self.get_eye_height(floor)
            sky_ratio = self.calculate_sky_ratio(eye_height, nearby_buildings)
            pitch_deg = min(15, floor * 0.5)
            result[floor] = {}

            for direction in directions:
                azimuth = DIRECTION_AZIMUTH.get(direction, 0)
                fov_h = min(90, 60 + floor * 0.5)
                viewpoint = ViewPoint(
                    floor=floor,
                    height_m=floor_elev,
                    eye_height_m=eye_height,
                    direction=direction,
                    azimuth_deg=azimuth,
                    horizon_angle_deg=pitch_deg,
                    fov_horizontal_deg=fov_h,
                    fov_vertical_deg=60.0,
                    view_distance_m=min(5000, 500 + floor * 100),
                    sky_ratio=sky_ratio,
                )
                viewpoint.context = self.get_view_quality_description(viewpoint)
                result[floor][direction] = viewpoint
        return result

    def get_floor_summary(self, floor):
        eye_height = self.get_eye_height(floor)
        floor_pct = floor / self.total_floors
        zone = "저층부" if floor_pct < 0.33 else "중층부" if floor_pct < 0.66 else "고층부"
        return {
            "floor": floor,
            "floor_pct": floor_pct,
            "zone": zone,
            "elevation_m": self.get_floor_elevation(floor),
            "eye_height_m": eye_height,
            "total_floors": self.total_floors,
        }
