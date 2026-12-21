"""기준값을 두는 곳. 기준값은 이 파일에만 적는다.

테스트 전에 정하고, 바꾸면 날짜와 이유를 docs/WORKLOG.md에 적는다.
"""

# 합격 기준 1: 취향지도
MIN_NOTES = 15  # 취향 노트 수
MIN_SOURCES = 2  # 노트 하나에 필요한 확인된 출처 수
MIN_ACADEMIC = 1  # 그중 논문이나 학술서 수

# Jev
# 모델 이름은 여기 한 곳에만 둔다. 같은 방식으로 부르는 다른 모델로 바꾸려면 이 줄만 고친다.
JEV_MODEL = "perplexity/pplx-decider-v1.3:free"
JEV_URL = "https://openrouter.ai/api/alpha/decisions"
JEV_TIMEOUT = 60  # 응답을 기다리는 시간(초)
JEV_PAUSE = 3.0  # 실제로 이어서 부를 때 사이에 쉬는 시간(초)

# Jev 반복 확인: 같은 질문을 여러 번 물어 답이 같은지 본다
JEV_REPEATS = 3  # 같은 질문을 묻는 횟수
JEV_SPREAD_LIMIT = 0.05  # 같은 항목의 확률이 이만큼 안에서만 달라지면 같은 답으로 본다

# 합격 기준 2: Jev 유사도 검증
SIMILARITY_PAIRS = 30  # 내가 먼저 단계를 매기는 취향 쌍 수
SIMILARITY_AGREEMENT = 0.7  # 내가 매긴 단계와 Jev의 단계가 같아야 하는 비율
SIMILARITY_BATCH = 15  # 한 요청에 담는 쌍 수

# 노트 연결(이웃 취향)
LINK_SCORE = 1.5  # 유사도 위치(0~2)가 이 값 이상이면 이웃으로 잇는다
MAX_NEIGHBORS = 4  # 노트 하나에 적는 이웃 수의 상한

# 에이전트
MAX_QUESTIONS = 12  # 한 사람에게 하는 질문 수의 상한
MAX_NAMES = 3  # 한 사람에게 말하는 이름 수의 상한
PRIOR_WEIGHT = 0.2  # 아무것도 모를 때의 가중치(15개 중 3개까지 맞을 수 있다고 본 값)
NAME_WEIGHT = 0.8  # 가중치가 이 값 이상이면 이름을 말한다
WEAK_NAME_WEIGHT = 0.3  # 더 물을 수 없는 취향의 가중치가 이 값 이상이면, 확신이 낮다고 밝히고 이름을 묻는다(2026-12-20에 더함)
NARROW_WEIGHT = 0.6  # 가중치가 이 값 이상인 취향이 생기면 탐색에서 좁히기로 넘어간다
NEIGHBOR_WEIGHT = 0.3  # 내 취향 페이지에서 이웃을 보여주는 기준(2026-12-21에 0.5에서 0.3으로 낮춤)
PAGE_EXAMPLES = 3  # 내 취향 페이지에 보여주는 대표 예의 수(노트에 적힌 순서대로)
PROBABILITY_FLOOR = 0.1  # Jev의 확률을 0.1~0.9 안으로 눌러, 답 한 번으로는 이름을 말하는 기준을 넘지 못하게 한다
PROBE_FEATURES = 1  # 질문 하나에 묻는 요소(노트에 적어 둔 묻는 말) 수(2026-12-21에 2에서 1로 바꿈)
PROBES_PER_TASTE = 3  # 취향 하나를 살피는 질문 수의 상한(2026-12-21에 2에서 3으로 바꿈)

# 실제 사용자 화면의 안전장치
MAX_ANSWER_CHARS = 500  # 답 하나의 글자 수 상한. 넘는 부분은 Jev에 보내지 않는다
SHORT_ANSWER_CHARS = 10  # 답이 이 글자 수 이하이면 한두 마디로 보고, 읽는 법을 Jev에 함께 보낸다(2026-12-21에 넣음)
LIVE_CALLS_PER_HOUR = 200  # 앱 전체가 한 시간에 Jev를 부르는 횟수의 상한

# 합격 기준 3: 질문 고르기(가상 사용자 테스트)
SIM_USERS = 200  # 가상 사용자 수
SIM_SEED = 1  # 가상 사용자를 뽑을 때 쓰는 값
SIM_REDUCTION = 0.25  # 무작위로 물을 때보다 평균 질문 수가 줄어야 하는 비율
SIM_HIT_RATE = 0.8  # 질문 12개 안에 말한 이름(3개까지)에 정답이 들어가야 하는 비율
SIM_LUKEWARM = 0.2  # 자기 취향을 물어도 미지근하게 답하는 가상 사용자의 비율
