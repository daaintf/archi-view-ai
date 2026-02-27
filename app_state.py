
# ── 세션 상태 초기화 ────────────────────────────────────────
if "lat"          not in st.session_state: st.session_state.lat = 37.5172
if "lng"          not in st.session_state: st.session_state.lng = 127.0473
if "address"      not in st.session_state: st.session_state.address = "서울특별시 강남구 테헤란로 427"
if "total_floors" not in st.session_state: st.session_state.total_floors = 20
if "floor_height" not in st.session_state: st.session_state.floor_height = 3.2
if "building_use" not in st.session_state: st.session_state.building_use = "업무시설 (오피스)"
if "render_style" not in st.session_state: st.session_state.render_style = "Photorealistic"
if "tab"          not in st.session_state: st.session_state.tab = "map"
if "renders"      not in st.session_state: st.session_state.renders = {}  # {filename: PIL.Image}
if "rendering"    not in st.session_state: st.session_state.rendering = False
if "last_capture_count" not in st.session_state: st.session_state.last_capture_count = 0
