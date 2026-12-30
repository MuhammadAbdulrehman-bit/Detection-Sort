async function toJpeg(image) {
  const canvas = new OffscreenCanvas(image.width, image.height);
  const ctx = canvas.getContext('2d');
  if (image instanceof ImageData) ctx.putImageData(image, 0, 0);
  else ctx.drawImage(image, 0, 0);
  return canvas.convertToBlob({ type: 'image/jpeg', quality: 0.8 });
}

onmessage = async ({ data }) => {
  try {
    const body = await toJpeg(data.image);
    const res = await fetch('/detect', {
      method: 'POST',
      headers: { 'Content-Type': 'image/jpeg' },
      body,
    });
    if (!res.ok) throw new Error(`YOLO server returned ${res.status}`);
    const detections = await res.json();   // [{bbox:[x,y,w,h], class, score}]
    postMessage({ detections, token: data.token, size: data.size });
  } catch (error) {
    postMessage({ error: error.message, token: data.token, size: data.size });
  }
};

postMessage({ ready: true });