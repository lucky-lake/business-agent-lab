"""취향지도 웹 앱. 좋아하는 것을 적으면 에이전트가 질문을 골라 취향의 이름을 찾아준다.

taste-map 폴더에서 실행한다.

    streamlit run app.py

화면은 세 단계다: 탐색 → 좁히기 → 내 취향 페이지.
사용자가 적은 글과 결정 기록은 이 화면에만 보여주고 파일로 남기지 않는다.
답의 길이와 Jev를 부르는 횟수에는 상한이 있다(tastemap/guard.py).
"""

from __future__ import annotations

import sys

import streamlit as st

from tastemap import agent, config, guard, jev, page, trace, vault

STAGES = [agent.EXPLORE, agent.NARROW, agent.PAGE]


def reset() -> None:
    for key in ("bot", "session", "action"):
        st.session_state.pop(key, None)


def key_ready() -> bool:
    """Jev를 부를 키가 있는지 본다. 키의 값은 화면에 내보내지 않는다."""
    try:
        jev.read_key()
    except jev.JevError:
        return False
    return True


def setup() -> None:
    if "bot" not in st.session_state:
        bot = agent.Agent(vault.read_tastes(), jev.Jev())  # LIVE: 답을 파일에 남기지 않는다
        st.session_state.bot = bot
        st.session_state.session = bot.start()
        st.session_state.action = None
    if st.session_state.action is None:
        st.session_state.action = st.session_state.bot.next(st.session_state.session)


def show_stage(bot: agent.Agent, session: agent.Session) -> None:
    now = bot.stage(session)
    st.caption(" → ".join(f"**{name}**" if name == now else name for name in STAGES))
    if not session.done:
        st.caption(f"질문 {len(session.turns)}/{config.MAX_QUESTIONS} · 말한 이름 {len(session.named)}/{config.MAX_NAMES}")


def show_trace(bot: agent.Agent, session: agent.Session) -> None:
    """에이전트가 무엇을 보고 왜 그렇게 정했는지. 아직 말하지 않은 취향의 이름은 가린다."""
    with st.expander("왜 이 질문인지"):
        shown = bot.names if session.done else session.named
        for record in session.records:
            st.markdown(f"- {record.step}번째 질문 뒤 · {record.stage} · {record.action}: {trace.masked(record, bot.names, shown)}")


def show_question(bot: agent.Agent, session: agent.Session, action: agent.Action) -> None:
    st.subheader("질문")
    st.markdown(action.question.text.replace("\n", "  \n"))
    with st.form("answer", clear_on_submit=True):
        text = st.text_area(
            "답",
            key="answer_text",
            label_visibility="collapsed",
            placeholder="편하게 적어 주세요.",
            max_chars=config.MAX_ANSWER_CHARS,
        )
        sent = st.form_submit_button("답하기")
    st.caption("적은 글은 취향을 가늠하려고 Jev(OpenRouter를 거침)에 보내며, 이 앱은 저장하지 않습니다. 이름이나 연락처 같은 개인정보는 적지 마세요.")
    if not sent:
        return
    text = guard.clean_answer(text)  # 화면의 글자 수 제한을 건너뛴 글도 여기서 잘린다
    if not text:
        st.warning("답을 적어 주세요.")
        return
    if not guard.SHARED.allow():
        st.warning("지금은 요청이 많아 잠시 쉬고 있습니다. 조금 뒤에 다시 답해 주세요.")
        return
    try:
        with st.spinner("Jev에게 묻는 중"):
            bot.observe(session, action.question, text)
    except jev.JevError as error:
        # 자세한 원인은 화면에 내보내지 않는다. 터미널에는 짧은 원인만 적는다.
        print(f"Jev 오류: {guard.brief(error)}", file=sys.stderr)
        st.error("Jev에게 묻지 못했습니다. 잠시 뒤에 다시 답해 주세요.")
        return
    st.session_state.action = None
    st.rerun()


def show_name(bot: agent.Agent, session: agent.Session, action: agent.Action) -> None:
    taste = bot.tastes[action.name]
    st.subheader("혹시 이 취향인가요?")
    st.markdown(f"## {taste.name} ({taste.name_en})")
    st.write(taste.summary)
    yes, no = st.columns(2)
    picked = None
    if yes.button("맞다", key="yes", use_container_width=True):
        picked = True
    if no.button("아니다", key="no", use_container_width=True):
        picked = False
    if picked is not None:
        bot.judge(session, action.name, picked)
        st.session_state.action = None
        st.rerun()


def link_line(found: list[dict]) -> str:
    return " · ".join(f"[{link['label']}]({link['url']})" for link in found)


def show_page(bot: agent.Agent, session: agent.Session) -> None:
    data = page.build(bot, session)
    st.subheader("내 취향")
    if data["unknown"]:
        st.info(f"아직 모르겠습니다. 질문 {data['questions']}개로는 기준을 넘는 취향을 찾지 못했습니다. 지도에 없는 취향일 수도 있습니다.")
    for card in data["cards"]:
        st.markdown(f"## {card['name']} ({card['name_en']})")
        st.caption(card["field"])
        st.write(card["summary"])
        st.markdown("**뿌리**")
        for line in card["roots"]:
            st.markdown(f"- {line}")
        st.markdown("**이웃 취향**")
        if not card["neighbors"]:
            st.markdown("- 기준을 넘는 이웃이 없습니다.")
        for near in card["neighbors"]:
            mark = " · 다른 분야" if near["other_field"] else ""
            st.markdown(f"- {near['name']} ({near['field']}{mark})")
        st.markdown("**더 찾아보려면**")
        for item in card["more"]:
            st.markdown(f"- {item['text']} · {link_line(item['links'])}")
        st.markdown("**웹에서 찾아보기**")
        st.markdown(link_line(card["links"]))
        st.caption("링크를 누르면 그 서비스의 검색 결과가 새 창에서 열립니다. 검색 결과는 이 앱이 확인한 내용이 아닙니다.")
        st.markdown("**출처**")
        for source in card["sources"]:
            link = f" [{source['url']}]({source['url']})" if source["url"] else ""
            st.markdown(f"- {source['text']}{link}")
    if st.button("처음부터 다시", key="again"):
        reset()
        st.rerun()


def main() -> None:
    st.set_page_config(page_title="취향지도")
    st.title("취향지도")
    st.caption("좋아하는 것은 분명한데 뭐라고 부르는지 모를 때, 그 취향의 이름을 찾아줍니다.")
    if not key_ready():
        st.error("OpenRouter 키가 없어 질문을 시작할 수 없습니다. 저장소 루트의 .env에 키를 적은 뒤 다시 실행해 주세요.")
        st.stop()
    setup()
    bot, session, action = st.session_state.bot, st.session_state.session, st.session_state.action
    show_stage(bot, session)
    if action.kind == agent.ASK:
        show_question(bot, session, action)
    elif action.kind == agent.NAME:
        show_name(bot, session, action)
    else:
        show_page(bot, session)
    show_trace(bot, session)


main()
