/**
 * PCM16 采集 AudioWorklet：线性插值重采样至 16kHz 并按 100ms 分帧输出。
 *
 * 重采样相位跨 128 样本块连续：每块各自从 0 起算会丢掉小数部分，
 * 48kHz 下实际只产出约 15750 样本/秒（音频被加速约 1.6%）。
 * 帧直接写入预分配的 Int16Array，避免音频线程里装箱数组 push/splice 的分配与搬移。
 */
class Pcm16CaptureProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    var opts = (options && options.processorOptions) || {};
    this.targetSampleRate = opts.targetSampleRate || 16000;
    this.frameSize = opts.frameSize || 1600;
    this.resampleRatio = sampleRate / this.targetSampleRate;
    // 下一个输出样本在当前块中的读取位置；-1 ≤ position < 0 表示落在上一块末样本与本块首样本之间
    this.position = 0;
    this.prevSample = 0;
    this.frame = new Int16Array(this.frameSize);
    this.frameLength = 0;
  }

  pushSample(sample) {
    var s = sample < -1 ? -1 : sample > 1 ? 1 : sample;
    this.frame[this.frameLength++] = s < 0 ? s * 0x8000 : s * 0x7fff;
    if (this.frameLength === this.frameSize) {
      var buffer = this.frame.buffer;
      this.port.postMessage({ type: "pcm", pcm: buffer }, [buffer]);
      this.frame = new Int16Array(this.frameSize);
      this.frameLength = 0;
    }
  }

  process(inputs) {
    var input = inputs[0];
    if (!input || !input[0] || input[0].length === 0) {
      return true;
    }
    var channel = input[0];
    var inputLen = channel.length;
    var ratio = this.resampleRatio;
    var prev = this.prevSample;
    var position = this.position;
    while (position < inputLen - 1) {
      var left = Math.floor(position);
      var weight = position - left;
      var a = left < 0 ? prev : channel[left];
      var b = channel[left + 1];
      this.pushSample(a + (b - a) * weight);
      position += ratio;
    }
    this.position = position - inputLen;
    this.prevSample = channel[inputLen - 1];
    return true;
  }
}

registerProcessor("pcm16-capture-processor", Pcm16CaptureProcessor);
