"""V-World 3D 지도 HTML 컴포넌트"""

def get_vworld_component(lat: float, lng: float, api_key: str, height_px: int = 580) -> str:
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
*{{margin:0;padding:0;box-sizing:border-box;}}
body{{background:#0a0a0c;font-family:'Segoe UI',sans-serif;overflow:hidden;}}
#vmap{{width:100%;height:{height_px}px;position:relative;}}

/* 컨트롤 바 */
#ctrl{{
  position:fixed;bottom:14px;left:50%;transform:translateX(-50%);
  display:flex;align-items:center;gap:10px;
  background:rgba(10,10,12,.92);border:1px solid #2a2a30;border-radius:10px;
  padding:10px 14px;backdrop-filter:blur(12px);z-index:9999;
  box-shadow:0 4px 24px rgba(0,0,0,.5);
}}
.lbl{{font-size:10px;color:#555;display:block;margin-bottom:3px;font-family:monospace;text-transform:uppercase;letter-spacing:.08em;}}
.group{{display:flex;flex-direction:column;}}

/* 층수 */
.floor-row{{display:flex;align-items:center;gap:5px;}}
.floor-val{{color:#c8ff57;font-weight:700;font-size:14px;min-width:36px;text-align:center;font-family:monospace;}}

/* 버튼 */
.btn{{background:#1a1a1f;border:1px solid #2a2a30;color:#e2e2e8;
      width:30px;height:30px;border-radius:5px;cursor:pointer;
      font-size:12px;font-weight:600;transition:.15s;display:flex;align-items:center;justify-content:center;}}
.btn:hover{{background:#c8ff57;color:#0a0a0c;border-color:#c8ff57;}}

/* 방향 버튼 */
.dir-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:3px;}}

/* 장면 이름 */
.name-input{{background:#1a1a1f;border:1px solid #2a2a30;color:#e2e2e8;
            padding:5px 8px;border-radius:5px;font-size:12px;width:130px;
            font-family:monospace;outline:none;}}
.name-input:focus{{border-color:#c8ff57;}}

/* 저장 버튼 */
.save-btn{{background:#c8ff57;color:#0a0a0c;border:none;padding:8px 18px;
           border-radius:6px;font-weight:700;font-size:13px;cursor:pointer;
           white-space:nowrap;transition:.15s;letter-spacing:.03em;}}
.save-btn:hover{{background:#d4ff6e;transform:scale(1.02);}}
.save-btn:active{{transform:scale(.97);}}

/* 플래시 */
#flash{{position:fixed;top:14px;right:14px;background:#c8ff57;color:#0a0a0c;
        padding:10px 18px;border-radius:8px;font-weight:700;font-size:13px;
        opacity:0;transition:opacity .3s;z-index:99999;pointer-events:none;}}

/* 로딩 오버레이 */
#loading{{position:fixed;inset:0;background:#0a0a0c;display:flex;flex-direction:column;
          align-items:center;justify-content:center;z-index:10000;}}
#loading .spinner{{width:36px;height:36px;border:3px solid #222;border-top-color:#c8ff57;
                   border-radius:50%;animation:spin .8s linear infinite;margin-bottom:14px;}}
#loading .msg{{color:#666;font-size:13px;font-family:monospace;}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}
</style>
</head>
<body>

<div id="loading">
  <div class="spinner"></div>
  <div class="msg">V-World 3D 로딩 중...</div>
</div>

<div id="vmap"></div>

<div id="ctrl">
  <!-- 층수 -->
  <div class="group">
    <span class="lbl">층수</span>
    <div class="floor-row">
      <button class="btn" onclick="chFloor(-5)">-5</button>
      <button class="btn" onclick="chFloor(-1)">-</button>
      <span class="floor-val" id="flVal">10F</span>
      <button class="btn" onclick="chFloor(1)">+</button>
      <button class="btn" onclick="chFloor(5)">+5</button>
    </div>
  </div>

  <!-- 방향 -->
  <div class="group">
    <span class="lbl">방향</span>
    <div class="dir-grid">
      <button class="btn" onclick="lookDir(315,'북서')">NW</button>
      <button class="btn" onclick="lookDir(0,'북')">N</button>
      <button class="btn" onclick="lookDir(45,'북동')">NE</button>
      <button class="btn" style="visibility:hidden"></button>
      <button class="btn" onclick="lookDir(270,'서')">W</button>
      <button class="btn" style="background:#222;cursor:default;font-size:8px;color:#444">•</button>
      <button class="btn" onclick="lookDir(90,'동')">E</button>
      <button class="btn" style="visibility:hidden"></button>
      <button class="btn" onclick="lookDir(225,'남서')">SW</button>
      <button class="btn" onclick="lookDir(180,'남')">S</button>
      <button class="btn" onclick="lookDir(135,'남동')">SE</button>
    </div>
  </div>

  <!-- 장면 이름 -->
  <div class="group">
    <span class="lbl">장면 이름</span>
    <input type="text" class="name-input" id="sceneName" value="10층_북쪽">
  </div>

  <!-- 저장 -->
  <div class="group" style="justify-content:flex-end;padding-top:14px;">
    <button class="save-btn" onclick="saveScene()">장면 저장</button>
  </div>
</div>

<div id="flash">저장됨!</div>

<script>
const LAT = {lat};
const LNG = {lng};
const API_KEY = "{api_key}";
let floor = 10;
let currentDir = 0;
let viewer = null;
const GH = 4.5, FH = 3.2;

function floorH(f) {{
  return f <= 1 ? GH + 1.5 : GH + (f - 2) * FH + 1.5;
}}

// V-World SDK 동적 로드
function loadVWorldSDK() {{
  return new Promise((resolve, reject) => {{
    const s = document.createElement('script');
    s.src = 'https://map.vworld.kr/js/webglMapInit.js.do?version=2.0&apiKey=' + API_KEY;
    s.onload = () => resolve();
    s.onerror = () => reject(new Error('SDK 로드 실패'));
    document.head.appendChild(s);
  }});
}}

async function initMap() {{
  try {{
    await loadVWorldSDK();
    document.getElementById('loading').querySelector('.msg').textContent = '지도 초기화 중...';

    // V-World 3D 초기화 시도
    vw.ol3.MapInit.init({{
      mapId: 'vmap',
      mapType: vw.ol3.MapType.HYBRID,
      initX: LNG,
      initY: LAT,
      initZoom: 17,
      is3D: true,
      callback: function() {{
        document.getElementById('loading').style.display = 'none';
        setTimeout(() => goToFloor(), 1500);
      }}
    }});
  }} catch(e) {{
    console.error('V-World 초기화 실패:', e);
    document.getElementById('loading').querySelector('.msg').textContent = '지도 로드 실패: ' + e.message;
  }}
}}

function getViewer() {{
  if (viewer) return viewer;
  for (const k of Object.keys(window)) {{
    try {{
      if (window[k]?.camera && window[k]?.scene && window[k]?.entities) {{
        viewer = window[k];
        return viewer;
      }}
    }} catch(e) {{}}
  }}
  return null;
}}

function goToFloor() {{
  const v = getViewer();
  if (!v) return;
  const h = floorH(floor);
  v.camera.flyTo({{
    destination: Cesium.Cartesian3.fromDegrees(LNG, LAT, h),
    orientation: {{
      heading: Cesium.Math.toRadians(currentDir),
      pitch: Cesium.Math.toRadians(-8),
      roll: 0
    }},
    duration: 0.6
  }});
}}

function chFloor(d) {{
  floor = Math.max(1, Math.min(150, floor + d));
  document.getElementById('flVal').textContent = floor + 'F';
  const dirs = {{0:'북',45:'북동',90:'동',135:'남동',180:'남',225:'남서',270:'서',315:'북서'}};
  document.getElementById('sceneName').value = floor + '층_' + (dirs[currentDir] || '뷰');
  goToFloor();
}}

function lookDir(deg, name) {{
  currentDir = deg;
  document.getElementById('sceneName').value = floor + '층_' + name;
  const v = getViewer();
  if (!v) return;
  v.camera.flyTo({{
    destination: Cesium.Cartesian3.fromDegrees(LNG, LAT, floorH(floor)),
    orientation: {{
      heading: Cesium.Math.toRadians(deg),
      pitch: Cesium.Math.toRadians(-8),
      roll: 0
    }},
    duration: 0.6
  }});
}}

function saveScene() {{
  const name = document.getElementById('sceneName').value || (floor + 'F_view');
  const v = getViewer();

  // canvas 찾기
  let canvas = v ? v.scene.canvas : document.querySelector('#vmap canvas');
  if (!canvas) {{
    alert('캔버스를 찾을 수 없어요.');
    return;
  }}

  // WebGL 강제 렌더
  if (v) v.scene.render();

  const dataURL = canvas.toDataURL('image/jpeg', 0.92);

  fetch('http://localhost:8599/capture', {{
    method: 'POST',
    headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{image: dataURL, label: name}})
  }})
  .then(r => r.json())
  .then(() => {{
    const f = document.getElementById('flash');
    f.textContent = name + ' 저장됨!';
    f.style.opacity = '1';
    setTimeout(() => f.style.opacity = '0', 2200);
    window.parent.postMessage({{type:'scene_saved', label:name}}, '*');
  }})
  .catch(() => {{
    // 서버 없으면 직접 다운로드
    const a = document.createElement('a');
    a.href = dataURL;
    a.download = name + '.jpg';
    a.click();
  }});
}}

initMap();
</script>
</body>
</html>"""
