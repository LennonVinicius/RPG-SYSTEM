class CapturePCM extends AudioWorkletProcessor {
 constructor(){super();this.remaining=Math.floor(sampleRate*20);}
 process(inputs){const channel=inputs[0]?.[0];if(channel&&this.remaining>0){const block=channel.slice(0,this.remaining);this.remaining-=block.length;this.port.postMessage(block,[block.buffer]);if(!this.remaining)this.port.postMessage('done');}return true;}
}
registerProcessor('capture-pcm',CapturePCM);
