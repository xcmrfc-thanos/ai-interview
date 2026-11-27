package com.aiinterview.server.asr;

import com.k2fsa.sherpa.onnx.OnlineRecognizer;
import com.k2fsa.sherpa.onnx.OnlineRecognizerResult;
import com.k2fsa.sherpa.onnx.OnlineStream;
import net.dreamlu.mica.voice.asr.OnlineAsrService;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/** 会话生命周期：close 必须回收 worker 线程，且原生 stream 只在解码结束后、在 worker 线程上释放一次。 */
class AsrSessionLifecycleTest {

    private static OnlineAsrService serviceWith(OnlineStream stream) {
        OnlineAsrService service = mock(OnlineAsrService.class);
        OnlineRecognizer recognizer = mock(OnlineRecognizer.class);
        when(service.createStream()).thenReturn(stream);
        when(service.getRecognizer()).thenReturn(recognizer);
        when(recognizer.isReady(stream)).thenReturn(false);
        when(recognizer.getResult(stream)).thenReturn(new OnlineRecognizerResult(
            "你好", new String[0], new float[0], new float[0]));
        when(recognizer.isEndpoint(stream)).thenReturn(false);
        return service;
    }

    private static long liveThreads(String name) {
        return Thread.getAllStackTraces().keySet().stream()
            .filter(t -> t.isAlive() && name.equals(t.getName()))
            .count();
    }

    @Test
    void closingSessionsReleasesTheirWorkerThreads() throws Exception {
        long before = liveThreads("asr-session");
        InProcessAsrProvider provider = new InProcessAsrProvider(serviceWith(mock(OnlineStream.class)));
        List<AsrSession> sessions = new ArrayList<>();
        for (int i = 0; i < 20; i++) {
            CountDownLatch decoded = new CountDownLatch(1);
            AsrSession session = provider.openSession(result -> decoded.countDown());
            session.acceptPcm(new byte[] {0x00, 0x00});  // 触发 worker 线程创建
            assertTrue(decoded.await(3, TimeUnit.SECONDS));
            sessions.add(session);
        }
        assertTrue(liveThreads("asr-session") >= before + 20);
        sessions.forEach(AsrSession::close);

        long deadline = System.currentTimeMillis() + 3000;
        while (liveThreads("asr-session") > before && System.currentTimeMillis() < deadline) {
            Thread.sleep(20);
        }
        assertEquals(before, liveThreads("asr-session"), "close 后 asr-session 线程应全部退出");
    }

    @Test
    void streamIsReleasedOnceOnWorkerAfterInFlightDecode() throws Exception {
        OnlineStream stream = mock(OnlineStream.class);
        CountDownLatch decoding = new CountDownLatch(1);
        CountDownLatch finishDecode = new CountDownLatch(1);
        AtomicBoolean decodeFinished = new AtomicBoolean();
        AtomicReference<String> releaseThread = new AtomicReference<>();
        AtomicBoolean releasedBeforeDecodeEnded = new AtomicBoolean();
        doAnswer(inv -> {
            decoding.countDown();
            finishDecode.await(3, TimeUnit.SECONDS);  // 模拟一次耗时解码
            decodeFinished.set(true);
            return null;
        }).when(stream).acceptWaveform(any(float[].class), anyInt());
        doAnswer(inv -> {
            releaseThread.set(Thread.currentThread().getName());
            releasedBeforeDecodeEnded.set(!decodeFinished.get());
            return null;
        }).when(stream).release();

        AsrSession session = new InProcessAsrProvider(serviceWith(stream)).openSession(result -> { });
        session.acceptPcm(new byte[] {0x00, 0x00});
        assertTrue(decoding.await(3, TimeUnit.SECONDS));
        session.close();             // 解码进行中关闭（I/O 线程）
        session.close();             // 重复关闭幂等
        finishDecode.countDown();

        long deadline = System.currentTimeMillis() + 3000;
        while (releaseThread.get() == null && System.currentTimeMillis() < deadline) {
            Thread.sleep(10);
        }
        verify(stream, times(1)).release();
        assertEquals("asr-session", releaseThread.get(), "release 应在 worker 线程执行");
        assertFalse(releasedBeforeDecodeEnded.get(), "不得在解码进行中释放原生 stream");
    }
}
