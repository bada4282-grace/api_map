import streamlit as st
import streamlit.components.v1 as components
import requests
import json
import os
from dotenv import load_dotenv
from datetime import datetime
import math
from openai import OpenAI

# --- 🛠️ 여기가 핵심입니다! (절대 지우지 마세요) ---
# 1. 현재 파일이 있는 폴더 경로를 찾습니다.
current_dir = os.path.dirname(os.path.abspath(__file__))

# 2. 그 경로에 있는 .env 파일을 지목합니다.
env_path = os.path.join(current_dir, '.env')

# 3. 강제로 파일을 로드합니다.
load_result = load_dotenv(dotenv_path=env_path)

# 4. (확인용) 화면 맨 위에 파일 찾았는지 표시하기
if load_result:
    st.success(f"📂 .env 로드 성공! (경로: {env_path})")
else:
    # 파일을 못 찾았다면, 폴더에 무슨 파일이 있는지 보여줍니다.
    st.error(f"😱 .env 파일을 못 찾음! (현재 폴더 파일 목록: {os.listdir(current_dir)})")
# -----------------------------------------------

# .env 파일에 저장된 정확한 이름으로 가져와야 합니다.
api_key = os.getenv("KAKAO_MAP_API_KEY")
rest_api_key = os.getenv("KAKAO_MAP_REST_API_KEY")       # 보통 KAKAO_REST_API_KEY 라고 씁니다
weather_api_key = os.getenv("WEATHER_API")   # .env에 저장한 이름이 이것인지 확인하세요!
openai_api_key = os.getenv("OPENAI_API")         # OpenAI 키도 가져옵니다

st.set_page_config(page_title="여행 코스 플래너", layout="wide", page_icon="🗺️")

def get_coordinates(place_name):
    key = os.getenv("KAKAO_MAP_REST_API_KEY")
    if not key:
        st.error("🚨 카카오 REST API 키가 로드되지 않았습니다. 변수명을 확인하세요.")
        return 37.5665, 126.9780, "키 오류"

    url = "https://dapi.kakao.com/v2/local/search/keyword.json"
    headers = {"Authorization": f"KakaoAK {key}"}
    params = {"query": place_name}
        
    try:
        response = requests.get(url, headers=headers, params=params)
        data = response.json()
        if data['documents']:
            doc = data['documents'][0]
            return float(doc['y']), float(doc['x']), doc['address_name']
    except Exception as e:
        st.error(f"좌표 검색 실패: {e}")
        pass
        
    return 37.5665, 126.9780, "서울특별시 중구"


def calculate_distance(p1, p2):
    """두 좌표 사이의 직선 거리 계산 (Haversine 공식)"""
    R = 6371  # 지구 반지름 (km)
    lat1, lon1 = math.radians(p1['lat']), math.radians(p1['lng'])
    lat2, lon2 = math.radians(p2['lat']), math.radians(p2['lng'])
    
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def optimize_route_logic(places):
    """가까운 곳부터 방문하는 'Nearest Neighbor' 알고리즘으로 순서 정렬"""
    if len(places) <= 2:
        return places
    
    unvisited = places[1:].copy() # 첫 번째 장소는 출발지로 고정
    optimized = [places[0]]
    
    while unvisited:
        current = optimized[-1]
        # 아직 방문하지 않은 곳 중 가장 가까운 곳 찾기
        next_place = min(unvisited, key=lambda p: calculate_distance(current, p))
        optimized.append(next_place)
        unvisited.remove(next_place)
        
    return optimized

def get_weather(lat, lon):
    api_key = os.getenv("WEATHER_API")
    if not api_key:
        st.error("🚨 날씨 API 키가 없습니다. .env 파일에 'OPENWEATHER_API_KEY'가 있는지 확인하세요.")
        return None, None, None

    url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={api_key}&units=metric&lang=kr"
    
    try:
        response = requests.get(url)
        res = response.json()
        
        # API 호출은 성공했지만 에러 메시지가 온 경우 (예: 키 오류)
        if response.status_code != 200:
            st.warning(f"날씨 정보를 못 가져왔어요: {res.get('message', '알 수 없는 오류')}")
            return None, None, None

        weather_desc = res['weather'][0]['description']
        temp = res['main']['temp']
        icon = res['weather'][0]['icon']
        icon_url = f"http://openweathermap.org/img/wn/{icon}@2x.png"
        return weather_desc, temp, icon_url
        
    except Exception as e:
        st.error(f"날씨 시스템 오류: {e}")
        return None, None, None

def get_ai_recommendation(region, weather_desc):
    client = OpenAI(api_key=os.getenv("OPENAI_API"))
    
    # AI에게 보낼 요청문 (맛집 리스트 삭제, 음식 2개 요청)
    prompt = f"""
    현재 여행 지역은 '{region}'이고, 날씨는 '{weather_desc}'입니다.
    이 날씨와 지역 분위기에 딱 어울리는 '지역 대표 음식' 2가지를 추천해줘.
    특정 식당 이름은 추천하지 말고, 오직 '메뉴'만 추천해줘.
    
    출력 형식:
    1. 🥘 [음식명 1]: [이 날씨에 추천하는 맛깔나는 이유]
    2. 🍜 [음식명 2]: [이 날씨에 추천하는 맛깔나는 이유]
    """

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"💡 AI 가이드가 휴식 중이에요: {e}"
    

# 세션 상태 초기화
if 'places' not in st.session_state:
    st.session_state.places = []
if 'routes' not in st.session_state:
    st.session_state.routes = []
if 'saved_plans' not in st.session_state:
    st.session_state.saved_plans = []

# 타이틀
st.title("🗺️ 여행 코스 플래너")
st.markdown("방문하고 싶은 장소를 검색하고 최적의 여행 경로를 만들어보세요!")

# 사이드바 - 장소 관리
with st.sidebar:
    st.header("📍 장소 관리")
    
    # 장소 검색 및 추가
    st.subheader("장소 검색 및 추가")
    place_name = st.text_input("장소 이름", placeholder="예: 남산타워, 강남역 맛집")
    
    if st.button("🔍 검색해서 추가하기", use_container_width=True):
        if place_name:
            # 주소(addr)까지 받아옵니다.
            lat, lng, addr = get_coordinates(place_name)
            
            new_place = {
                'id': len(st.session_state.places),
                'name': place_name,
                'lat': lat,
                'lng': lng,
                'address': addr, # 주소 추가!
                'order': len(st.session_state.places)
            }
            st.session_state.places.append(new_place)
            st.rerun()
    
    # 추가된 장소 목록
    st.subheader("📋 방문 장소 목록")
    
    if st.session_state.places:
        for idx, place in enumerate(st.session_state.places):
            col1, col2, col3 = st.columns([3, 1, 1])
            with col1:
                st.write(f"{idx + 1}. {place['name']}")
            with col2:
                if idx > 0 and st.button("⬆️", key=f"up_{idx}"):
                    st.session_state.places[idx], st.session_state.places[idx-1] = \
                        st.session_state.places[idx-1], st.session_state.places[idx]
                    st.rerun()
            with col3:
                if st.button("🗑️", key=f"del_{idx}"):
                    st.session_state.places.pop(idx)
                    st.rerun()
        
        st.divider()
        
        # 사이드바 내 '🎯 최적 경로 생성' 버튼 부분
        if st.button("🎯 최적 경로 생성", use_container_width=True, type="primary"):
            if len(st.session_state.places) > 1:
                optimized_list = optimize_route_logic(st.session_state.places)
                st.session_state.places = optimized_list
                
                # 거리 계산 및 자동차 소요 시간(40km/h) 계산
                total_dist = 0
                for i in range(len(optimized_list) - 1):
                    total_dist += calculate_distance(optimized_list[i], optimized_list[i+1])
                
                st.session_state.total_distance = total_dist
                # 자동차 기준: (거리 / 40km/h) * 60분
                st.session_state.total_time = (total_dist / 40) * 60 
                
                st.success("최적 경로와 자동차 소요 시간이 계산되었습니다!")
                st.rerun()
            else:
                st.warning("경로를 최적화하려면 최소 2개 이상의 장소가 필요합니다.")
        
        if st.button("🗑️ 전체 삭제", use_container_width=True):
            st.session_state.places = []
            st.session_state.routes = []
            st.rerun()
        
        # 일정 저장
        st.divider()
        st.subheader("💾 일정 저장")
        plan_name = st.text_input("일정 이름", placeholder="예: 서울 1일 코스")
        if st.button("저장하기", use_container_width=True):
            if plan_name and st.session_state.places:
                saved_plan = {
                    'name': plan_name,
                    'date': datetime.now().strftime("%Y-%m-%d %H:%M"),
                    'places': st.session_state.places.copy(),
                    'total_distance': st.session_state.get('total_distance', 0),
                    'total_time': st.session_state.get('total_time', 0)
                }
                st.session_state.saved_plans.append(saved_plan)
                st.success(f"'{plan_name}' 저장됨!")
    else:
        st.info("아직 추가된 장소가 없습니다.\n장소를 검색하거나 추가해주세요.")
    
    # 저장된 일정 목록
    if st.session_state.saved_plans:
        st.divider()
        st.subheader("📂 저장된 일정")
        for idx, plan in enumerate(st.session_state.saved_plans):
            with st.expander(f"{plan['name']} ({plan['date']})"):
                st.write(f"장소 수: {len(plan['places'])}개")
                if plan.get('total_distance'):
                    st.write(f"총 거리: {plan['total_distance']:.1f}km")
                if plan.get('total_time'):
                    st.write(f"총 시간: {plan['total_time']:.0f}분")
                
                col1, col2 = st.columns(2)
                with col1:
                    if st.button("불러오기", key=f"load_{idx}"):
                        st.session_state.places = plan['places'].copy()
                        # 저장된 통계 데이터 복원
                        st.session_state.total_distance = plan.get('total_distance', 0)
                        st.session_state.total_time = plan.get('total_time', 0)
                        st.success(f"'{plan['name']}' 일정을 불러왔습니다!")
                        st.rerun()
                with col2:
                    if st.button("삭제", key=f"delete_plan_{idx}"):
                        st.session_state.saved_plans.pop(idx)
                        st.rerun()

# 메인 영역 - 지도
places_json = json.dumps(st.session_state.places)

# --- 날씨 정보 표시 로직 ---
if st.session_state.places:
    # 첫 번째 방문지 기준
    first_place = st.session_state.places[0]
    
    # 17개 광역 지자체 판별 로직 (짧은 이름도 인식하도록 수정)
    region_map = {
        "서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시",
        "인천": "인천광역시", "광주": "광주광역시", "대전": "대전광역시",
        "울산": "울산광역시", "세종": "세종특별자치시", "경기": "경기도",
        "강원": "강원특별자치도", "충북": "충청북도", "충청북도": "충청북도",
        "충남": "충청남도", "충청남도": "충청남도", "전북": "전북특별자치도",
        "전라북도": "전북특별자치도", "전남": "전라남도", "전라남도": "전라남도",
        "경북": "경상북도", "경상북도": "경상북도", "경남": "경상남도",
        "경상남도": "경상남도", "제주": "제주특별자치도"
    }
    
    # 주소명에서 지역 추출 (예: "부산 해운대구..." -> "부산" 감지 -> "부산광역시" 변환)
    detected_region = "알 수 없는 지역"
    addr = first_place.get('address', "")
    
    for key, val in region_map.items():
        if key in addr:
            detected_region = val
            break
    
    # 주소명에서 지역 추출 (예: "서울특별시 강남구..." -> "서울특별시")
    detected_region = "알 수 없는 지역"
    # 장소 데이터에 'address'가 저장되어 있다면 사용 (아래 버튼 로직 수정 참고)
    addr = first_place.get('address', "")
    for key, val in region_map.items():
        if key in addr:
            detected_region = val
            break

    # 날씨 데이터 가져오기
    desc, temp, icon = get_weather(first_place['lat'], first_place['lng'])

    if desc:
        with st.container():
            col1, col2 = st.columns([1, 5])
            with col1:
                st.image(icon, width=70)
            with col2:
                st.markdown(f"### 🌡️ {detected_region} 현재 날씨")
                st.write(f"**상태:** {desc} | **현재 기온:** {temp}°C")

    # --- 날씨 로직 아래쪽에 추가 ---
    if desc: # 날씨 정보를 성공적으로 가져왔다면
        with st.expander("🤖 AI 현지 가이드의 특급 추천", expanded=True):
            # AI 추천 가져오기 (세션 상태를 활용해 한 번만 호출하도록 최적화 가능)
            if 'ai_suggest' not in st.session_state or st.session_state.get('last_region') != detected_region:
                with st.spinner(f"{detected_region}의 맛집을 찾고 있어요..."):
                    st.session_state.ai_suggest = get_ai_recommendation(detected_region, desc)
                    st.session_state.last_region = detected_region
            
            st.markdown(st.session_state.ai_suggest)

# 1. 지도의 중심 좌표 결정 로직
# 지도 HTML 만들기 직전에 이 로직이 꼭 있어야 합니다!
# 1. 지도의 중심 좌표 결정 로직
# 지도 HTML 만들기 직전에 이 로직이 꼭 있어야 합니다!
col_left, col_right = st.columns([1, 1]) # 1:1 비율로 나눔

with col_left:
    # 1. 지도의 중심 좌표 결정 로직
    if st.session_state.places:
        last_place = st.session_state.places[-1]
        center_lat, center_lng = last_place['lat'], last_place['lng']
    else:
        center_lat, center_lng = 37.5665, 126.9780

    # (디버깅용) 현재 중심 좌표가 어디로 잡혔는지 화면에 출력해보기
    st.write(f"현재 지도 중심 좌표: 위도 {center_lat}, 경도 {center_lng}")

    map_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <script src="https://dapi.kakao.com/v2/maps/sdk.js?appkey={api_key}&libraries=services"></script>
        <style>
            #map {{ 
                width: 100%; 
                height: 500px; 
                border-radius: 20px; /* 모서리 라운드 처리 */
                box-shadow: 0 4px 15px rgba(0,0,0,0.1); /* 그림자 효과 */
            }}
            body {{ margin: 0; padding: 0; }}
        </style>
    </head>
    <body>
        <div id="map"></div>
        <script>
            var map;
            var places = {places_json};
            
            function initMap() {{
                var mapContainer = document.getElementById('map');
                var mapOption = {{ center: new kakao.maps.LatLng({center_lat}, {center_lng}), level: 3 }};
                map = new kakao.maps.Map(mapContainer, mapOption);

                if (places.length > 0) {{
                    drawPlaces();
                    drawRoute();
                    var bounds = new kakao.maps.LatLngBounds();
                    for (var i = 0; i < places.length; i++) {{
                        bounds.extend(new kakao.maps.LatLng(places[i].lat, places[i].lng));
                    }}
                    map.setBounds(bounds);
                }}
            }}

            function drawPlaces() {{
                places.forEach((p, i) => {{
                    var marker = new kakao.maps.Marker({{
                        map: map,
                        position: new kakao.maps.LatLng(p.lat, p.lng)
                    }});
                    var info = new kakao.maps.InfoWindow({{
                        content: '<div style="padding:5px;font-size:12px;"><b>' + (i+1) + '. ' + p.name + '</b></div>'
                    }});
                    info.open(map, marker);
                }});
            }}

            function drawRoute() {{
                if (places.length < 2) return;
                var path = places.map(p => new kakao.maps.LatLng(p.lat, p.lng));
                new kakao.maps.Polyline({{
                    path: path, strokeWeight: 5, strokeColor: '#FF0000', strokeOpacity: 0.7
                }}).setMap(map);
            }}
            initMap();
        </script>
    </body>
    </html>
    """
    # 📌 여기 들여쓰기가 위쪽 map_html 변수 선언 위치와 똑같아야 합니다!
    components.html(map_html, height=520)

with col_right:
    # 우측 상단에 요약 정보 표시
    if st.session_state.places:
        st.subheader("📊 코스 요약")
        dist = st.session_state.get('total_distance', 0)
        time = st.session_state.get('total_time', 0)
        
        # 가독성 좋은 시간 변환
        time_text = f"{int(time // 60)}시간 {int(time % 60)}분" if time >= 60 else f"{int(time)}분"
        
        st.info(f"📍 **방문지:** {len(st.session_state.places)}개 | 🚗 **소요 시간:** {time_text} | 📏 **거리:** {dist:.1f}km")
        
        st.subheader("📅 상세 일정")
        
        # --- 📌 여기서부터 2단 분리 로직 시작 ---
        # 전체 장소 개수와 중간 지점 계산
        total_places = len(st.session_state.places)
        mid_idx = (total_places + 1) // 2  # 홀수일 경우 왼쪽을 1개 더 길게
        
        # 상세 일정 영역을 다시 좌/우 2개로 나눔
        sub_col1, sub_col2 = st.columns(2)
        
        # 1. 왼쪽 열 (1번 ~ 중간 번호)
        with sub_col1:
            for idx in range(mid_idx):
                place = st.session_state.places[idx]
                st.markdown(f"**{idx + 1}. {place['name']}**")
                
                # 마지막 장소가 아니라면 화살표 표시
                if idx < total_places - 1:
                    st.caption("⬇️ 자동차 이동")

        # 2. 오른쪽 열 (중간 다음 번호 ~ 끝 번호) - 빨간 박스 위치!
        with sub_col2:
            for idx in range(mid_idx, total_places):
                place = st.session_state.places[idx]
                st.markdown(f"**{idx + 1}. {place['name']}**")
                
                # 마지막 장소가 아니라면 화살표 표시
                if idx < total_places - 1:
                    st.caption("⬇️ 자동차 이동")
                    
    else:
        st.info("사이드바에서 장소를 추가하면 상세 일정이 여기에 표시됩니다.")
        
# 사용 가이드
with st.expander("💡 사용 방법"):
    st.markdown("""
    ### 기본 사용법
    1. **장소 추가**: 왼쪽 사이드바에서 장소 이름을 입력하고 '지도에서 검색' 또는 '직접 추가'
    2. **지도 검색**: 지도 왼쪽 상단의 검색창에서 장소를 검색하고 클릭하여 추가
    3. **순서 변경**: 장소 목록에서 ⬆️ 버튼으로 순서 조정
    4. **경로 생성**: '최적 경로 생성' 버튼으로 자동 경로 계산
    5. **일정 저장**: 일정 이름을 입력하고 '저장하기'로 나중에 다시 사용
    
    ### 주요 기능
    - 🔍 실시간 장소 검색 (카카오맵 API)
    - 📍 클릭으로 간편하게 장소 추가
    - 🎯 자동 최적 경로 계산
    - 📊 총 거리 및 예상 시간 표시
    - 💾 여러 일정 저장 및 관리
    - 📤 일정 공유 가능
    """)
