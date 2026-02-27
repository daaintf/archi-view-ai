# -*- coding: utf-8 -*-
"""
V-World 3D 자동 스크린샷 캡처
Playwright로 V-World 3D 지도를 열고
층별 높이 + 방향으로 카메라를 이동해 스크린샷 촬영
"""

import time
import math
import io
import asyncio
from PIL import Image
from playwright.async_api import async_playwright

DIRECTION_HEADING = {
    "북":  0.0,
    "북동": 45.0,
    "동":  90.0,
    "남동": 135.0,
    "남":  180.0,
    "남서": 225.0,
    "서":  270.0,
    "북서": 315.0,
}


class VWorld3DCapture:

    def __init__(self, api_key: str, headless: bool = True):
        self.api_key = api_key
        self.headless = headless

    def _floor_to_height(self, floor: int, floor_height: float = 3.2, ground_floor_height: float = 4.5) -> float:
        if floor == 1:
            return ground_floor_height + 1.5
        return ground_floor_height + (floor - 2) * floor_height + 1.5

    def capture_floor_views(self, lat, lng, floor, directions, floor_height=3.2, ground_floor_height=4.5, wait_seconds=4.0):
        import threading
        screenshots = {}
        exception_holder = [None]

        def run_in_thread():
            try:
                asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                result = loop.run_until_complete(
                    self._capture_async(lat, lng, floor, directions, floor_height, ground_floor_height, wait_seconds)
                )
                screenshots.update(result)
            except Exception as e:
                exception_holder[0] = e
            finally:
                try:
                    loop.close()
                except:
                    pass

        t = threading.Thread(target=run_in_thread)
        t.start()
        t.join(timeout=180)

        if exception_holder[0]:
            raise exception_holder[0]
        return screenshots

    async def _capture_async(self, lat, lng, floor, directions, floor_height, ground_floor_height, wait_seconds):
        height_m = self._floor_to_height(floor, floor_height, ground_floor_height)
        screenshots = {}

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=self.headless,
                args=["--no-sandbox", "--disable-gpu", "--window-size=1280,800"]
            )
            context = await browser.new_context(viewport={"width": 1280, "height": 800})
            page = await context.new_page()

            # V-World 3D 지도 열기 - mapType=3D 파라미터로 직접 3D 모드
            # vworld 3D URL 형식: lon, lat, alt(고도), heading, tilt
            init_url = (
                f"https://map.vworld.kr/map/maps.do"
                f"?mapType=3D"
                f"&basemap=SATELLITE"
            )
            print(f"  [3D] 지도 초기화 중...")
            await page.goto(init_url, wait_until="networkidle", timeout=30000)
            await page.wait_for_timeout(3000)

            # Cesium 로딩 대기
            try:
                await page.wait_for_function(
                    "document.querySelector('canvas') !== null",
                    timeout=15000
                )
                await page.wait_for_timeout(2000)
                print(f"  [3D] Canvas 감지 완료")
            except:
                print(f"  [3D] Canvas 대기 타임아웃")

            for direction in directions:
                heading_deg = DIRECTION_HEADING.get(direction, 0.0)

                # JS로 Cesium 카메라 직접 제어
                # V-World는 내부적으로 Cesium 사용
                js_camera = f"""
                (() => {{
                    let viewer = null;

                    if (window.vw) {{
                        if (window.vw.Map3D) viewer = window.vw.Map3D._viewer || window.vw.Map3D.viewer;
                        if (!viewer && window.vw.map) viewer = window.vw.map._viewer;
                    }}

                    if (!viewer && window.Cesium) {{
                        for (let k of Object.keys(window)) {{
                            try {{
                                if (window[k] && window[k].camera && window[k].scene) {{
                                    viewer = window[k];
                                    break;
                                }}
                            }} catch(e) {{}}
                        }}
                    }}

                    if (viewer) {{
                        const cam = viewer.camera;
                        const pos = Cesium.Cartesian3.fromDegrees({lng}, {lat}, {height_m});
                        cam.flyTo({{
                            destination: pos,
                            orientation: {{
                                heading: Cesium.Math.toRadians({heading_deg}),
                                pitch: Cesium.Math.toRadians(-8),
                                roll: 0
                            }},
                            duration: 0
                        }});
                        return "cesium_ok";
                    }}
                    return "no_viewer";
                }})()
                """

                result = await page.evaluate(js_camera)
                print(f"  [3D] {floor}층 {direction}쪽 카메라: {result}")

                if result == "no_viewer":
                    # Cesium을 못 찾으면 URL로 직접 이동
                    fallback_url = (
                        f"https://map.vworld.kr/map/maps.do"
                        f"?mapType=3D&basemap=SATELLITE"
                        f"&center={lng},{lat}"
                        f"&altitude={height_m}"
                        f"&heading={heading_deg}"
                        f"&tilt=82"
                    )
                    await page.goto(fallback_url, wait_until="networkidle", timeout=20000)
                    await page.wait_for_timeout(int(wait_seconds * 1000))
                else:
                    await page.wait_for_timeout(int(wait_seconds * 1000))

                # UI 요소 숨기기
                await page.evaluate("""
                    () => {
                        const selectors = [
                            '#header', '#footer', '.gnb', '.lnb',
                            '.toolbar', '#vw-controller',
                            '.cesium-viewer-toolbar',
                            '.cesium-viewer-bottom',
                            '.vw-scale', '.vw-zoom',
                            '#searchForm', '.search-wrap',
                            '#map-cont > div:not(#vmap)'
                        ];
                        selectors.forEach(s => {
                            document.querySelectorAll(s).forEach(el => {
                                el.style.setProperty('display', 'none', 'important');
                            });
                        });
                    }
                """)
                await page.wait_for_timeout(500)

                # 스크린샷
                shot = await page.screenshot(full_page=False)
                img = Image.open(io.BytesIO(shot))
                screenshots[direction] = img
                print(f"  [3D] {floor}층 {direction}쪽 캡처 완료 (높이 {height_m:.1f}m)")

            await browser.close()
        return screenshots

    def capture_all_floors(self, lat, lng, target_floors, directions, floor_height=3.2, ground_floor_height=4.5):
        results = {}
        for floor in target_floors:
            print(f"\n[3D 캡처] {floor}층...")
            results[floor] = self.capture_floor_views(
                lat=lat, lng=lng, floor=floor,
                directions=directions,
                floor_height=floor_height,
                ground_floor_height=ground_floor_height,
            )
        return results
