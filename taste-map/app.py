"""What's My Taste: 취향지도 프로젝트의 웹 앱. 좋아하는 것을 적으면 에이전트가 질문을 골라 취향의 이름을 찾아준다.

taste-map 폴더에서 실행한다.

    streamlit run app.py

화면은 세 단계다: 탐색 → 좁히기 → 내 취향 페이지.
탐색과 좁히기에서는 에이전트의 질문과 사용자의 답이 대화처럼 쌓이고, 끝나면 내 취향 페이지가 나온다.
사용자가 적은 글과 결정 기록은 이 화면에만 보여주고 파일로 남기지 않는다.
답의 길이와 Jev를 부르는 횟수에는 상한이 있다(tastemap/guard.py).
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

from tastemap import agent, config, guard, jev, page, trace, vault

APP_NAME = "What's My Taste"  # 화면에 보이는 앱 이름. 프로젝트와 지도의 이름은 취향지도다
STAGES = [agent.EXPLORE, agent.NARROW, agent.PAGE]
WHY = {agent.ASK: "왜 이 질문인지", agent.NAME: "왜 이 이름인지"}
STYLE = Path(__file__).resolve().parent / "assets" / "terminal.css"  # 맥의 터미널 창 느낌을 내는 스타일
TITLE_BAR = (
    '<div class="tm-titlebar"><span class="tm-dot tm-red"></span><span class="tm-dot tm-yellow"></span>'
    '<span class="tm-dot tm-green"></span><span class="tm-title">whats-my-taste — 취향의 이름 찾기</span></div>'
)
NOTICE = "적은 글은 취향을 가늠하려고 Jev(OpenRouter를 거침)에 보내며, 이 앱은 저장하지 않습니다. 이름이나 연락처 같은 개인정보는 적지 마세요."


def show_frame() -> None:
    """창 머리와 스타일을 넣는다. 정해 둔 글자만 넣고 사용자가 적은 글은 넣지 않는다."""
    st.html(f"<style>{STYLE.read_text(encoding='utf-8')}</style>{TITLE_BAR}")


def reset() -> None:
    for key in ("bot", "session", "action", "chat", "seen"):
        st.session_state.pop(key, None)


def key_ready() -> bool:
    """Jev를 부를 키가 있는지 본다. 키의 값은 화면에 내보내지 않는다."""
    try:
        jev.read_key()
    except jev.JevError:
        return False
    return True


def say(role: str, text: str, **more) -> None:
    """대화에 말 하나를 더한다. 대화는 이 화면이 열려 있는 동안만 기억한다."""
    st.session_state.chat.append({"role": role, "text": text, **more})


def message(bot: agent.Agent, action: agent.Action) -> str:
    """에이전트가 고른 행동을 대화에 적을 글로 바꾼다."""
    if action.kind == agent.ASK:
        text = action.question.text.replace("\n", "  \n")
        if action.follows:  # 맞다고 한 이름의 이웃을 확인하는 질문
            return f"**{action.follows}**의 이웃 취향도 끌리는지 확인해 볼게요. 그만 보려면 아래의 '지금 결과 보기'를 누르세요.\n\n{text}"
        return text
    taste = bot.tastes[action.name]
    lead = "더 물어볼 것이 남지 않았습니다. 확신은 낮지만, 혹시 이 취향인가요?" if action.weak else "혹시 이 취향인가요?"
    return f"{lead}\n\n**{taste.name} ({taste.name_en})**\n\n{taste.summary}"


def setup() -> None:
    if "bot" not in st.session_state:
        bot = agent.Agent(vault.read_tastes(), jev.Jev())  # LIVE: 답을 파일에 남기지 않는다
        st.session_state.bot = bot
        st.session_state.session = bot.start()
        st.session_state.action = None
        st.session_state.chat = []
        st.session_state.seen = 0  # 대화에 이미 붙인 결정 기록의 수
    if st.session_state.action is None:
        bot, session = st.session_state.bot, st.session_state.session
        action = bot.next(session)  # 에이전트가 다음 행동을 고른다
        st.session_state.action = action
        if action.kind != agent.FINISH:
            # 지난 행동 뒤에 본 것(답 반영)부터 이번 결정까지의 기록을 이 말에 붙인다
            records = (st.session_state.seen, len(session.records))
            st.session_state.seen = len(session.records)
            say("assistant", message(bot, action), kind=action.kind, records=records)


def show_stage(bot: agent.Agent, session: agent.Session) -> None:
    now = bot.stage(session)
    st.caption(" → ".join(f"**{name}**" if name == now else name for name in STAGES))
    if not session.done:
        st.caption(f"질문 {len(session.turns)}/{config.MAX_QUESTIONS} · 말한 이름 {len(session.named)}/{config.MAX_NAMES}")


def show_chat(bot: agent.Agent, session: agent.Session, action: agent.Action, live: bool) -> None:
    """지금까지의 대화. live이면 말마다 에이전트가 본 것과 고른 이유를 펼쳐 볼 수 있다.

    아직 말하지 않은 취향의 이름은 이유에서 가린다.
    """
    shown = [*session.named, *([action.name] if action.kind == agent.NAME else [])]
    chat = st.session_state.chat
    for index, entry in enumerate(chat):
        with st.chat_message(entry["role"]):
            if entry["role"] == "user":
                st.text(entry["text"])  # 사용자가 적은 글은 꾸밈 문법으로 읽지 않고 글자 그대로 보여준다
                continue
            st.markdown(entry["text"])
            if not live:
                continue
            start, end = entry["records"]
            with st.expander(WHY[entry["kind"]]):
                for record in session.records[start:end]:
                    st.markdown(f"- {record.action}: {trace.masked(record, bot.names, shown)}")
            if index == len(chat) - 1 and action.kind == agent.NAME:
                judge_name(bot, session, action)


def judge_name(bot: agent.Agent, session: agent.Session, action: agent.Action) -> None:
    yes, no = st.columns(2)
    picked = None
    if yes.button("맞다", key="yes"):
        picked = True
    if no.button("아니다", key="no"):
        picked = False
    if picked is not None:
        bot.judge(session, action.name, picked)
        say("user", "맞다" if picked else "아니다")
        st.session_state.action = None
        st.rerun()


def offer_stop(bot: agent.Agent, session: agent.Session) -> None:
    """맞다고 한 이름이 있으면, 더 묻지 않고 바로 결과를 볼 수 있게 한다."""
    if session.confirmed and st.button("지금 결과 보기", key="finish"):
        say("user", "지금 결과 보기")
        st.session_state.action = bot.stop(session)
        st.rerun()


def take_answer(bot: agent.Agent, session: agent.Session, action: agent.Action) -> None:
    st.caption(NOTICE)
    text = st.chat_input("편하게 적어 주세요.", key="answer_text", max_chars=config.MAX_ANSWER_CHARS)
    if text is None:
        return
    text = guard.clean_answer(text)  # 화면의 글자 수 제한을 건너뛴 글도 여기서 잘린다
    if not text:
        st.warning("답을 적어 주세요.")
        return
    if not guard.SHARED.allow():
        st.warning("지금은 요청이 많아 잠시 쉬고 있습니다. 조금 뒤에 다시 답해 주세요.")
        return
    with st.chat_message("user"):
        st.text(text)
    try:
        with st.spinner("Jev에게 묻는 중"):
            bot.observe(session, action.question, text)
    except jev.JevError as error:
        # 자세한 원인은 화면에 내보내지 않는다. 터미널에는 짧은 원인만 적는다.
        print(f"Jev 오류: {guard.brief(error)}", file=sys.stderr)
        st.error("Jev에게 묻지 못했습니다. 잠시 뒤에 다시 답해 주세요.")
        return
    say("user", text)
    st.session_state.action = None
    st.rerun()


def link_line(found: list[dict]) -> str:
    return " · ".join(f"[{link['label']}]({link['url']})" for link in found)


def plain(text: str) -> str:
    """노트의 글을 글자 그대로 보이게 한다. 물결표 둘 사이의 글은 취소선으로 읽히기 때문이다(1958~1965 … 1959~1960)."""
    return text.replace("~", "\\~")


def guide(card: dict) -> str:
    """더 알아가기: 대표 예, 찾아볼 말, 요즘 소식을 한 묶음으로 적는다. 링크는 모두 검색 결과로 간다."""
    lines = []
    if card["examples"]:
        lines.append("- 대표적인 것")
        lines += [f"  - {plain(item['text'])} · {link_line(item['links'])}" for item in card["examples"]]
    lines.append("- 이런 말로 찾아보세요")
    lines += [f"  - {plain(item['text'])} · {link_line(item['links'])}" for item in card["more"]]
    lines.append(f"  - {card['name']} · {link_line(card['links'])}")
    lines.append("- 요즘 소식 (최근 한 달의 검색 결과)")
    lines.append(f"  - {link_line(card['recent'])}")
    return "\n".join(lines)


def show_page(bot: agent.Agent, session: agent.Session) -> None:
    data = page.build(bot, session)
    st.subheader("내 취향")
    if data["unknown"]:
        st.info(f"아직 모르겠습니다. 질문 {data['questions']}개로는 기준을 넘는 취향을 찾지 못했습니다. 지도에 없는 취향일 수도 있습니다.")
    for card in data["cards"]:
        st.markdown(f"## {card['name']} ({card['name_en']})")
        st.caption(card["field"])
        st.markdown(plain(card["summary"]))
        st.markdown("**특징**")
        for line in card["features"]:
            st.markdown(f"- {plain(line)}")
        st.markdown("**뿌리**")
        for line in card["roots"]:
            st.markdown(f"- {plain(line)}")
        st.markdown("**이웃 취향**")
        if not card["neighbors"]:
            st.markdown("- 기준을 넘는 이웃이 없습니다.")
        for near in card["neighbors"]:
            mark = " · 다른 분야" if near["other_field"] else ""
            st.markdown(f"- {near['name']} ({near['field']}{mark})")
        st.markdown("**더 알아가기**")
        st.markdown(guide(card))
        st.caption("링크를 누르면 그 서비스의 검색 결과가 새 창에서 열립니다. 검색 결과는 이 앱이 확인한 내용이 아닙니다.")
        with st.expander("참고한 자료"):  # 근거는 글 사이에 넣지 않고, 눌러야 보이게 접어 둔다
            for source in card["sources"]:
                link = f" [{source['url']}]({source['url']})" if source["url"] else ""
                st.markdown(f"- {source['text']}{link}")
                used = card["places"].get(source["name"])
                if used:
                    st.caption("참고한 곳: " + plain(" · ".join(used)))


def show_ending(bot: agent.Agent, session: agent.Session, action: agent.Action) -> None:
    """내 취향 페이지 아래에 나눈 대화와 결정 기록 전체를 접어 둔다. 끝난 뒤에는 이름을 가리지 않는다."""
    with st.expander("나눈 대화"):
        show_chat(bot, session, action, live=False)
    with st.expander("에이전트의 결정 기록"):
        for record in session.records:
            st.markdown(f"- {record.step}번째 질문 뒤 · {record.stage} · {record.action}: {record.reason}")
    if st.button("처음부터 다시", key="again"):
        reset()
        st.rerun()


def main() -> None:
    st.set_page_config(page_title=APP_NAME)
    show_frame()
    st.title(APP_NAME)
    st.caption("좋아하는 것은 분명한데 뭐라고 부르는지 모를 때, 그 취향의 이름을 찾아줍니다.")
    if not key_ready():
        st.error("OpenRouter 키가 없어 질문을 시작할 수 없습니다. 저장소 루트의 .env에 키를 적은 뒤 다시 실행해 주세요.")
        st.stop()
    setup()
    bot, session, action = st.session_state.bot, st.session_state.session, st.session_state.action
    show_stage(bot, session)
    if action.kind == agent.FINISH:
        show_page(bot, session)
        show_ending(bot, session, action)
        return
    show_chat(bot, session, action, live=True)
    if action.kind == agent.ASK:
        offer_stop(bot, session)
        take_answer(bot, session, action)


main()
