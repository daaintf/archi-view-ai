# -*- coding: utf-8 -*-
from dotenv import load_dotenv
import os, base64, io, time
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

import streamlit as st
from PIL import Image

def _get_key(name):
    """env -> st.secrets fallback"""
    v = os.getenv(name, "")
    if not v:
        try:
            v = st.secrets.get(name, "")
        except Exception:
            v = ""
    return v

NANO_KEY = _get_key("NANOBANANA_API_KEY")
LAT, LNG   = 37.5172, 127.0473
VWORLD_URL = (
    f"https://map.vworld.kr/map/maps.do"
    f"?mapType=3D&basemap=SATELLITE&lon={LNG}&lat={LAT}&zoom=17"
)
SAVE_DIR = os.path.join(os.path.dirname(__file__), "renders")
os.makedirs(SAVE_DIR, exist_ok=True)

st.set_page_config(
    page_title="ArchView AI",
    layout="centered",
    initial_sidebar_state="collapsed"
)
for k, v in [("images", []), ("renders", [])]:
    if k not in st.session_state:
        st.session_state[k] = v

# ── CSS ──────────────────────────────────────────────────
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Syne:wght@700;800&display=swap');
:root{--bg:#080809;--s1:#0f0f12;--s2:#161619;--bdr:#1e1e24;--bdr2:#2a2a32;
      --acc:#c8ff57;--txt:#dddde8;--mu:#555560;}
*{box-sizing:border-box;margin:0;padding:0;}
html,body,.stApp{background:var(--bg)!important;color:var(--txt);font-family:'Syne',sans-serif;}
.stApp>header,.stDeployButton{display:none!important;}
section[data-testid="stSidebar"]{display:none!important;}
.block-container{padding:2rem 1.5rem 5rem!important;max-width:760px!important;}
div[data-testid="stVerticalBlock"]{gap:0!important;}
.logo{font-size:1.4rem;font-weight:800;margin-bottom:2px;}
.logo span{color:var(--acc);}
.logo-sub{font-size:.6rem;color:var(--mu);font-family:'DM Mono',monospace;
  letter-spacing:.15em;text-transform:uppercase;margin-bottom:28px;}
.step{background:var(--s1);border:1px solid var(--bdr);border-radius:12px;
  padding:22px;margin-bottom:14px;}
.srow{display:flex;align-items:center;gap:12px;margin-bottom:14px;}
.sn{width:26px;height:26px;border-radius:50%;background:var(--s2);
  border:1px solid var(--bdr2);display:flex;align-items:center;justify-content:center;
  font-size:.63rem;font-weight:700;font-family:'DM Mono',monospace;color:var(--mu);flex-shrink:0;}
.sn.on{background:var(--acc);color:#080809;border-color:var(--acc);}
.st{font-size:.9rem;font-weight:700;}
.ss{font-size:.63rem;color:var(--mu);font-family:'DM Mono',monospace;margin-top:2px;}
.vbtn{display:flex;align-items:center;justify-content:space-between;background:var(--s2);
  border:1px solid var(--bdr2);border-radius:8px;padding:14px 16px;
  text-decoration:none;transition:.2s;}
.vbtn:hover{border-color:var(--acc);background:#0c1600;}
.vt{font-size:.86rem;font-weight:700;color:var(--txt);}
.vu{font-size:.6rem;font-family:'DM Mono',monospace;color:var(--mu);margin-top:2px;}
.va{width:28px;height:28px;border-radius:50%;background:var(--acc);
  display:flex;align-items:center;justify-content:center;
  font-size:.8rem;color:#080809;font-weight:700;}
.hint{background:var(--s2);border:1px solid var(--bdr);border-radius:6px;
  padding:10px 13px;margin-top:9px;font-size:.63rem;color:var(--mu);
  font-family:'DM Mono',monospace;line-height:2;}
.hint b{color:#bbb;}
.icount{font-size:.65rem;font-family:'DM Mono',monospace;color:var(--mu);margin-top:6px;}
.icount b{color:var(--acc);}
div[data-testid="stFileUploadDropzone"]{
  background:var(--s2)!important;border:2px dashed var(--bdr2)!important;border-radius:8px!important;}
div[data-testid="stFileUploadDropzone"]:hover{
  border-color:var(--acc)!important;background:#0c1600!important;}
div[data-testid="stFileUploadDropzone"] button{
  background:var(--acc)!important;color:#080809!important;
  border:none!important;font-weight:700!important;}
.rcard{background:var(--s2);border:1px solid var(--bdr2);border-radius:10px;
  overflow:hidden;margin-top:14px;}
.rcard img{width:100%;display:block;}
.rrow{display:flex;align-items:center;justify-content:space-between;padding:10px 13px;}
.rl{font-size:.75rem;font-weight:600;}
.sb{background:var(--acc);color:#080809;border:none;padding:7px 18px;border-radius:5px;
  font-weight:700;font-size:.75rem;cursor:pointer;text-decoration:none;
  font-family:'Syne',sans-serif;}
.sb:hover{background:#b8ef47;}
::-webkit-scrollbar{width:4px;}
::-webkit-scrollbar-thumb{background:var(--bdr2);border-radius:2px;}
</style>""", unsafe_allow_html=True)

# ── HEADER ───────────────────────────────────────────────
st.markdown("""
<div class="logo">ARCH<span>VIEW</span></div>
<div class="logo-sub">gemini-3-pro-image-preview &nbsp;&#183;&nbsp; NanoBanana Pro</div>
""", unsafe_allow_html=True)

# ── STEP 1: V-World ──────────────────────────────────────
st.markdown(f"""
<div class="step">
  <div class="srow">
    <div class="sn on">1</div>
    <div>
      <div class="st">V-World 3D 지도에서 장면 캡처</div>
      <div class="ss">원하는 층/방향으로 카메라 조절 후 Win+Shift+S 캡처</div>
    </div>
  </div>
  <a href="{VWORLD_URL}" target="_blank" class="vbtn">
    <div>
      <div class="vt">V-World 3D 지도 열기</div>
      <div class="vu">map.vworld.kr &nbsp;&#183;&nbsp; 위성 + 3D 건물</div>
    </div>
    <div class="va">&#x2197;</div>
  </a>
  <div class="hint">
    <b>우클릭 드래그</b> &nbsp;카메라 각도 &nbsp;&#183;&nbsp;
    <b>스크롤</b> &nbsp;줌 &nbsp;&#183;&nbsp;
    <b>Win+Shift+S</b> &nbsp;화면 캡처 &nbsp;&#183;&nbsp;
    <b>Ctrl+V</b> &nbsp;아래 2단계에 붙여넣기
  </div>
</div>
""", unsafe_allow_html=True)

# ── STEP 2: 업로드 ───────────────────────────────────────
n = len(st.session_state.images)
st.markdown(f"""
<div class="step">
  <div class="srow">
    <div class="sn {'on' if n == 0 else ''}">2</div>
    <div>
      <div class="st">장면 업로드</div>
      <div class="ss">클릭 / 드래그 / Ctrl+V 붙여넣기 &nbsp;&#183;&nbsp; 최대 4장</div>
    </div>
  </div>
""", unsafe_allow_html=True)

# Ctrl+V → file input 포워딩
st.components.v1.html("""<script>
(function(){
  function fwd(file){
    var inp=window.parent.document.querySelector('input[type="file"]');
    if(!inp) return;
    var dt=new DataTransfer(); dt.items.add(file);
    Object.defineProperty(inp,'files',{value:dt.files,configurable:true});
    inp.dispatchEvent(new Event('change',{bubbles:true}));
  }
  window.parent.document.addEventListener('paste',function(e){
    var its=(e.clipboardData||e.originalEvent.clipboardData).items;
    for(var i=0;i<its.length;i++){
      if(its[i].kind==='file'&&its[i].type.startsWith('image/')){
        fwd(new File([its[i].getAsFile()],'paste_'+Date.now()+'.png',{type:its[i].type}));
        break;
      }
    }
  });
})();
</script>""", height=0)

uploaded = st.file_uploader(
    "이미지 업로드 (클릭 / 드래그 / Ctrl+V)",
    type=["png", "jpg", "jpeg", "webp"],
    accept_multiple_files=True,
    key="uploader",
)
if uploaded:
    existing = [x["name"] for x in st.session_state.images]
    changed = False
    for f in uploaded:
        if f.name not in existing and len(st.session_state.images) < 4:
            pil = Image.open(f).convert("RGB")
            buf = io.BytesIO()
            pil.save(buf, "JPEG", quality=90)
            b64 = base64.b64encode(buf.getvalue()).decode()
            st.session_state.images.append({"name": f.name, "pil": pil, "b64": b64})
            existing.append(f.name)
            changed = True
    if changed:
        st.rerun()

if st.session_state.images:
    cols = st.columns(min(len(st.session_state.images), 4))
    to_del = None
    for i, img in enumerate(st.session_state.images):
        with cols[i]:
            st.image(img["pil"], use_container_width=True)
            if st.button("삭제", key=f"del_{i}", use_container_width=True):
                to_del = i
    if to_del is not None:
        st.session_state.images.pop(to_del)
        st.session_state.renders = []
        st.rerun()

n = len(st.session_state.images)
st.markdown(f'<div class="icount"><b>{n}</b> / 4장 업로드됨</div>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# ── STEP 3: 렌더링 + 저장 ────────────────────────────────
n = len(st.session_state.images)
st.markdown(f"""
<div class="step">
  <div class="srow">
    <div class="sn {'on' if n > 0 else ''}">3</div>
    <div>
      <div class="st">실사 변환 &amp; 저장</div>
      <div class="ss">V-World 3D &rarr; 초고해상도 드론 항공사진</div>
    </div>
  </div>
""", unsafe_allow_html=True)

can = n > 0 and bool(NANO_KEY)
lbl = ("변환하기" if can
       else "이미지를 먼저 업로드하세요" if n == 0
       else "API 키 없음 (.env 확인)")
render_btn = st.button(lbl, disabled=not can,
                       use_container_width=True, key="rbtn", type="primary")

# 렌더 결과
if st.session_state.renders:
    for r in st.session_state.renders:
        st.markdown(f"""
<div class="rcard">
  <img src="data:image/jpeg;base64,{r['b64']}">
  <div class="rrow">
    <div class="rl">{r['name']}</div>
    <a class="sb" href="data:image/jpeg;base64,{r['b64']}"
       download="{r['name']}.jpg">저장</a>
  </div>
</div>""", unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)

# ── NanoBanana Pro 고정 프롬프트 ─────────────────────────────
NANO_PROMPT = """Image-to-image realism enhancement only.
Absolute camera lock.
Zero geometry change.
Zero composition change.
Zero perspective change.

Transform this V-WORLD 3D aerial map into a hyper-realistic aerial drone photograph of a real Korean city.

STRICT PRESERVATION RULES (DO NOT MODIFY ANY STRUCTURE):
- Keep camera angle EXACTLY identical.
- Keep camera height and field of view EXACTLY identical.
- Keep crop and framing EXACTLY identical.
- Preserve ALL building geometry, layout, massing, proportions, and placements 100%.
- Do NOT redesign, reinterpret, or stylize architecture.
- Do NOT move, rotate, resize, add, or remove any object.
- Preserve all road widths, intersections, and block shapes exactly.

This is NOT architectural redesign.
This is ONLY realism and material enhancement.

REALISTIC KOREAN URBAN DETAILS (Enhance ONLY materials and surface realism):

1) Building Materials
- realistic Korean apartment facade textures (light concrete, painted stucco, neutral tones)
- subtle aging and weathering
- realistic balcony railings
- window glass with natural sky reflection
- rooftop water tanks and mechanical equipment typical in Korean apartments
- realistic rooftop waterproofing textures

2) Roads & Ground
- natural Korean asphalt tone (slightly gray, not deep black)
- subtle tire wear
- realistic crosswalk paint (Korean standard zebra pattern)
- sidewalk paving blocks common in Korea
- street drainage covers
- realistic parking lot markings

3) Vegetation (Korean urban context)
- realistic Korean street trees (zelkova, ginkgo, pine variations)
- natural density variation
- seasonal neutral green tone
- soft shadow penetration through trees
- subtle lawn color variation

4) Lighting (Balanced Korean aerial survey feel)
- soft late afternoon sunlight
- warm but natural tone (not orange)
- realistic atmospheric haze typical in Korean cities
- balanced exposure
- no harsh highlights
- no overexposed rooftops
- physically accurate long shadows
- slight air pollution haze in far distance (very subtle)

5) Camera Realism
- slight real drone lens distortion (very subtle)
- natural dynamic range
- ultra high resolution
- realistic aerial survey photography
- no CGI look
- no architectural rendering style
- no dramatic contrast
- no over-saturation
- natural Korean color grading

Style:
Ultra photorealistic.
Hyper realistic.
High resolution drone photography.
Real Korean metropolitan aerial photograph.
Natural documentary realism."""

NANO_NEGATIVE = "blurry, distorted, low quality, cartoon, anime, CGI rendering, architectural visualization style, overexposed, underexposed, over-saturated, dramatic contrast, text, watermark, redesigned buildings, changed geometry, moved objects, added objects, removed objects"

# ── 렌더링 실행 ───────────────────────────────────────────
if render_btn and st.session_state.images:
    from core.nanobanana import NanoBananaClient

    st.session_state.renders = []
    total = len(st.session_state.images)
    bar = st.progress(0, text="렌더링 시작...")

    nb = NanoBananaClient(NANO_KEY)

    for i, img_data in enumerate(st.session_state.images):
        name = os.path.splitext(img_data["name"])[0]
        bar.progress(i / total, text=f"렌더링 중: {i+1}/{total}")

        try:
            result = nb.render(
                prompt=NANO_PROMPT,
                negative_prompt=NANO_NEGATIVE,
                input_image=img_data["pil"],
            )
        except Exception as e:
            st.error(f"{name} 실패: {e}")
            continue

        if result:
            buf = io.BytesIO()
            result.save(buf, "JPEG", quality=95)
            b64 = base64.b64encode(buf.getvalue()).decode()
            out = os.path.join(SAVE_DIR, f"render_{name}.jpg")
            result.save(out, "JPEG", quality=95)
            st.session_state.renders.append({
                "name": f"render_{name}",
                "b64": b64,
                "path": out,
            })
        else:
            st.warning(f"{name}: 이미지 생성 실패 (응답에 이미지 없음)")

    bar.progress(1.0, text=f"완료! {len(st.session_state.renders)}장 저장됨")
    time.sleep(0.4)
    st.rerun()
