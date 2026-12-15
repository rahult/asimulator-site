'use strict';

class TransactionTrace {
  constructor(svg, packets) {
    const lane = { 'tx-coord': 82, 'shard-a': 156, 'shard-b': 230 };
    const ticks = [];
    const spans = new Map();
    const paths = [];
    const dots = [];
    this.svg = svg;
    this.packets = packets;
    this.x = ms => 172 + (ms - 100) * 9.6;
    this.lane = lane;
    svg.setAttribute('viewBox', '0 0 896 278');
    for (let ms = 100; ms <= 170; ms++) {
      const x = this.x(ms);
      ticks.push(`<path class="ticks" d="M${x} 39v-${ms%10 === 0 ? 10 : ms%5 === 0 ? 6 : 3}"/>`);
      if (ms%10 === 0) {
        ticks.push(`<text class="ruler" x="${x}" y="19" text-anchor="middle">${ms} ms</text>
          <path class="guide" d="M${x} 42V266"/>`);
      }
    }
    ['Coordinator', 'Shard A', 'Shard B'].forEach((name, i) => {
      const y = 82 + i*74;
      ticks.push(`<text class="lane" x="18" y="${y+5}">${name}</text><path class="channel" d="M141 ${y}H878"/>`);
    });
    for (const msg of packets) {
      const x = this.x(msg.sent);
      const y = lane[msg.from];
      const dest = lane[msg.to];
      const width = this.x(msg.received) - x;
      const kind = msg.duplicate ? 'Retry' : msg.kind === 'CommitAck' ? 'ACK' : msg.kind;
      const label = kind === 'ACK' && msg.received - msg.sent > 10 ? 'Delayed ACK' : kind;
      const key = [msg.sent, msg.from, msg.kind, msg.duplicate].join('/');
      if (!spans.has(key)) {
        const style = msg.duplicate ? 'retry' : msg.kind === 'Prepare' ? '' : kind === 'ACK' ? 'ack' : 'vote';
        spans.set(key, `<rect x="${x+2}" y="${y-13}" width="${width-4}" height="26" rx="2" class="interval ${style}"/>
          <text x="${x+width/2}" y="${y+4.5}" text-anchor="middle" class="msg-label">${label}</text>`);
      }
      const sign = Math.sign(dest-y);
      const ex = this.x(msg.received) + (msg.from === 'shard-a' || msg.to === 'shard-a' ? -5 : 0);
      const ey = dest - sign * 16;
      paths.push(`<path class="message" d="M${ex} ${y+sign*14}V${ey}m-3 ${-sign*5}l3 ${sign*5}l3 ${-sign*5}"/>`);
      dots.push(`<circle r="4.2" visibility="hidden" class="packet${msg.duplicate?' repeat':''}"/>`);
    }
    const body = paths.join('') + [...spans.values()].join('');
    svg.innerHTML = `<defs><clipPath id="elapsed"><rect x="0" y="0" width="896" height="278"/></clipPath></defs>
      <path class="ticks" d="M172 39H844"/>${ticks.join('')}
      <g class="trace-dim">${body}</g><g clip-path="url(#elapsed)">${body}</g>
      <g class="cursor"><path d="M0 36V266" stroke-width="1.5"/><path d="M-5 28H5L0 36Z"/></g>${dots.join('')}`;
    this.cursor = svg.querySelector('.cursor');
    this.reveal = svg.querySelector('clipPath rect');
    this.dots = svg.querySelectorAll('.packet');
  }

  render(ms, moving) {
    const x = this.x(ms);
    this.cursor.setAttribute('transform', 'translate(' + x + ' 0)');
    this.reveal.setAttribute('width', x + 1);
    for (let i = 0; i < this.packets.length; i++) {
      const packet = this.packets[i];
      const dot = this.dots[i];
      const visible = moving && ms >= packet.sent && ms < packet.received;
      dot.setAttribute('visibility', visible ? 'visible' : 'hidden');
      if (!visible) continue;
      const fraction = (ms - packet.sent) / (packet.received - packet.sent);
      const fromY = this.lane[packet.from], toY = this.lane[packet.to];
      const y = fromY + (toY - fromY) * Math.max(0, (fraction - .58) / .42);
      const offset = packet.from === 'shard-a' || packet.to === 'shard-a' ? -5 : 0;
      const px = Math.min(this.x(packet.received) + offset, this.x(packet.sent) + fraction * (packet.received - packet.sent) * 16.55);
      dot.setAttribute('transform', 'translate(' + px + ' ' + y + ')');
    }
  }
}
