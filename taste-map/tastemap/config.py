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
