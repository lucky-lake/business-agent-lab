"""받침에 맞는 조사를 고르는 코드. 결정 기록의 문장에 취향 이름이나 숫자를 넣을 때 쓴다."""

# 조사 짝. 앞의 것이 받침 있는 말 뒤에, 뒤의 것이 받침 없는 말 뒤에 온다.
PAIRS = (("은", "는"), ("이", "가"), ("을", "를"), ("으로", "로"))
DIGITS = "영일이삼사오육칠팔구"  # 숫자를 읽는 소리
RIEUL = 8  # 받침 ㄹ의 번호. "으로/로"는 ㄹ 뒤에서도 "로"다


def josa(word: str, particle: str) -> str:
    """word 뒤에 붙일 조사를 준다. particle은 짝의 어느 쪽을 적어도 된다(예: "을" 또는 "를").

    끝 글자가 숫자면 읽는 소리로 본다. 끝 글자가 한글도 숫자도 아니면 받침이 없는 것으로 본다.
    """
    closed, opened = next(pair for pair in PAIRS if particle in pair)
    last = word[-1:]
    if last and last in "0123456789":
        last = DIGITS[int(last)]
    if not ("가" <= last <= "힣"):
        return opened
    final = (ord(last) - ord("가")) % 28
    if closed == "으로" and final == RIEUL:
        return opened
    return closed if final else opened
