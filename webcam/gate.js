const gateMode = new URLSearchParams(location.search).get('source') === 'dahua';
let gateController;

// FFmpeg returns consecutive JPEG images. Keep only the latest complete frame
// while the detector is busy, so a slow laptop does not replay old footage.
async function readGateFrames(signal, onFrame) {
  const response = await fetch('/gate-feed', {signal, headers:{'X-Camera':'gate'}});
  if (!response.ok) throw new Error(response.statusText);
  const reader = response.body.getReader();
  let parts = [];
  let previousByte = -1;
  let size = 0;
  while (!signal.aborted) {
    const {value, done} = await reader.read();
    if (done) throw new Error('Dahua stream ended. Check the connection and restart the camera.');
    let start = 0;
    for (let i=0; i<value.length; i++) {
      if (previousByte === 255 && value[i] === 217) {
        parts.push(value.subarray(start,i+1));
        onFrame(new Blob(parts,{type:'image/jpeg'}));
        parts = [];
        start = i+1;
        size = 0;
      }
      previousByte = value[i];
    }
    if (start < value.length) parts.push(value.subarray(start));
    size += value.length-start;
    if (size > 8000000) throw new Error('Invalid camera frame');
  }
}

function startGate(token) {
  gateController = new AbortController();
  let latest = null;
  let drawing = false;
  async function render() {
    drawing = true;
    try {
      while (latest && token === generation) {
        const frame = latest;
        latest = null;
        const image = await createImageBitmap(frame);
        try {
          if (token !== generation) return;
          if (canvas.width !== image.width || canvas.height !== image.height || !sampleReady) {
            resizeFrame(image.width,image.height);
            sampleReady = true;
          }
          displayFrame(image, token);
        } finally {
          image.close();
        }
        statusLine.textContent = 'Dahua gate camera connected';

      }
    } catch (error) {
      if (token === generation) stop(error.message);
    } finally {
      drawing = false;
    }
  }
  let sampleReady = false;
  readGateFrames(gateController.signal, frame => {
    latest = frame;
    if (!drawing) render();
  }).catch(error => {
    if (token === generation) stop(error.message);
  });
}
