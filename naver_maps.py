import streamlit as st
import os
from dotenv import load_dotenv
from streamlit_js_eval import get_geolocation
import streamlit.components.v1 as components
import folium
from streamlit_folium import st_folium
from math import radians, cos, sin, asin, sqrt

# 1. 환경 변수 로드 및 변수명 통일
load_dotenv()
# 변수명을 소문자로 통일합니다.
naver_client_id = " "

st.set_page_config(page_title="위치 기반 서비스", layout="wide")

# 2. ID 확인용 디버깅 메시지
if naver_client_id:
    st.sidebar.success(f"✅ 네이버 ID 로드 성공: {naver_client_id[:5]}***")
else:
    st.sidebar.error("❌ .env 파일의 NAVER_CLIENT_ID를 확인해주세요.")

# --- 유틸리티 함수: 거리 계산 ---
def calculate_distance(lat1, lon1, lat2, lon2):
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    km = 6371 * c
    return round(km, 2)

# --- 네이버 지도 API HTML 생성 함수 (하나로 통합) ---
# 기존에 두 개나 있던 generate_naver_map 함수를 지우고 이 하나만 남기세요.
def generate_naver_map(lat, lng, search_query=""):
    # 상단에서 로드한 naver_client_id 변수를 사용합니다.
    if not naver_client_id:
        return "<h3 style='color:red;'>ID가 없습니다. .env 파일을 확인하세요.</h3>"
    
    html_code = f"""
    <div id="map" style="width:100%;height:500px;"></div>
    <script type="text/javascript" src="https://openapi.map.naver.com/openapi/v3/maps.js?ncpClientId={naver_client_id}"></script>
    <script>
        var mapOptions = {{
            center: new naver.maps.LatLng({lat}, {lng}),
            zoom: 16
        }};
        var map = new naver.maps.Map('map', mapOptions);
        var marker = new naver.maps.Marker({{
            position: new naver.maps.LatLng({lat}, {lng}),
            map: map
        }});
    </script>
    """
    return html_code

# --- 샘플 데이터 ---
SAMPLE_PLACES = [
    {"name": "스타벅스 강남점", "lat": 37.4979, "lng": 127.0276},
    {"name": "역삼 도서관", "lat": 37.5000, "lng": 127.0350},
    {"name": "강남역 맛집", "lat": 37.4985, "lng": 127.0285}
]

# --- 메인 로직 ---
st.title("📍 위치 기반 스마트 대시보드")

location = get_geolocation()

if location:
    curr_lat = location['coords']['latitude']
    curr_lng = location['coords']['longitude']
    
    st.write("### 🚀 주요 기능")
    col_btn1, col_btn2, col_search = st.columns([1, 1, 3])
    
    with col_btn1:
        st.button("🔄 내 위치 새로고침")
    with col_btn2:
        find_nearest = st.button("📏 가까운 순 찾기")
    with col_search:
        search_query = st.text_input("🔍 네이버 지도에서 장소 검색 (엔터)", placeholder="예: 맛집, 카페")

    # --- 화면 분할 (50% : 50%) ---
    left_col, right_col = st.columns(2)

    with left_col:
        st.subheader("🌐 Folium 지도")
        m = folium.Map(location=[curr_lat, curr_lng], zoom_start=15)
        folium.Marker([curr_lat, curr_lng], icon=folium.Icon(color="red")).add_to(m)
        st_folium(m, use_container_width=True, height=500, key="folium_map")

    with right_col:
        st.subheader("💚 네이버 API 지도")
        # 수정된 함수 호출
        naver_map_html = generate_naver_map(curr_lat, curr_lng, search_query)
        components.html(naver_map_html, height=520)

        if search_query:
            st.info(f"💡 '{search_query}'에 대한 결과는 네이버 지도에서 크게 볼 수 있습니다.")
            search_url = f"https://map.naver.com/v5/search/{search_query}"
            st.link_button("👉 네이버 지도에서 검색 결과 보기", search_url)
else:
    st.info("브라우저의 위치 권한을 승인해주세요.")