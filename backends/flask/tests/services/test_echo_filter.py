from services.asr_service import AsrResult
from services.copilot_stream import CopilotStream
from services.echo_filter import EchoFilter


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_microphone_echo_of_system_speech_is_detected():
    clock = Clock()
    echo = EchoFilter(clock=clock)
    echo.record_system("请介绍一下你最有代表性的项目，以及你在里面的角色。", is_final=True)
    assert echo.is_echo("介绍一下你最有代表性的项目以及你在里面的角色")
    assert not echo.is_echo("我负责交易链路重构，把下单延迟降了七成")
    assert not echo.is_echo("好的")  # 过短不判定
    clock.now += 30
    assert not echo.is_echo("介绍一下你最有代表性的项目以及你在里面的角色")  # 超出时间窗


class Provider:
    def __init__(self):
        self.subscribers = {}

    def subscribe(self, session_id, callback):
        self.subscribers[session_id] = callback

    def start_session(self, session_id, source="mixed"):
        pass

    def close(self, session_id, source=None):
        pass


def test_stream_drops_microphone_echo_only_when_system_audio_present():
    emitted, handled = [], []
    stream = CopilotStream(Provider(), lambda e, p: emitted.append((e, p)),
                           result_handler=lambda sid, r: handled.append((r.source, r.text)))
    stream.start("s1", source="microphone")
    stream.start("s1", source="system")
    push = stream.provider.subscribers["s1"]

    push(AsrResult("你们的限流阈值是怎么确定的", is_final=True, source="system", speaker="interviewer"))
    push(AsrResult("你们的限流阈值是怎么确定的", is_final=True, source="microphone", speaker="candidate"))  # 回声
    push(AsrResult("我们先做全链路压测找容量拐点", is_final=True, source="microphone", speaker="candidate"))

    texts = [(p.get("source"), p["text"]) for e, p in emitted if e == "transcript_final"]
    assert texts == [("system", "你们的限流阈值是怎么确定的"), ("microphone", "我们先做全链路压测找容量拐点")]
    assert ("microphone", "你们的限流阈值是怎么确定的") not in handled


def test_microphone_only_session_keeps_everything():
    emitted = []
    stream = CopilotStream(Provider(), lambda e, p: emitted.append((e, p)))
    stream.start("s1", source="microphone")
    stream.provider.subscribers["s1"](
        AsrResult("你们的限流阈值是怎么确定的", is_final=True, source="microphone", speaker="candidate"))
    assert [p["text"] for e, p in emitted if e == "transcript_final"] == ["你们的限流阈值是怎么确定的"]
