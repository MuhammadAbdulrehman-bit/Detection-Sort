import {FilesetResolver, FaceDetector, ImageEmbedder} from './face/vision_bundle.mjs';

let detector, embedder;
const crop = document.createElement('canvas');
crop.width = crop.height = 160;

export async function initializeFaces() {
  const files = await FilesetResolver.forVisionTasks('/face/wasm');
  detector = await FaceDetector.createFromOptions(files, {
    baseOptions: {modelAssetPath:'/face/detector.tflite'}, minDetectionConfidence:0.65
  });
  embedder = await ImageEmbedder.createFromOptions(files, {
    baseOptions:{modelAssetPath:'/face/facenet.tflite'}, l2Normalize:true
  });
}

export function faces(image) {
  return detector.detect(image).detections;
}

export function descriptor(image, face) {
  const box = face.boundingBox;
  if (Math.min(box.width, box.height) < 38) return null;
  const [left,right] = face.keypoints;
  const angle = Math.atan2((right.y-left.y)*image.height,(right.x-left.x)*image.width);
  const ctx = crop.getContext('2d');
  ctx.resetTransform();
  ctx.fillStyle = '#777';
  ctx.fillRect(0,0,160,160);
  ctx.translate(80,80);
  const scale = 160 / (1.18*Math.max(box.width,box.height));
  ctx.scale(scale,scale);
  ctx.rotate(-angle);
  ctx.drawImage(image,-box.originX-box.width/2,-box.originY-box.height/2);
  return Array.from(embedder.embed(crop).embeddings[0].floatEmbedding);
}

export function identify(vector, gallery) {
  const scores = Object.entries(gallery).map(([name, refs]) => {
    const similarities = refs.map(ref => ref.reduce((sum,x,i)=>sum+x*vector[i],0));
    return {name,score:Math.max(...similarities)};
  }).sort((a,b)=>b.score-a.score);
  const best = scores[0];
  return best && best.score >= 0.65 && best.score-(scores[1]?.score ?? 0) >= 0.08
    ? best.name : 'Unknown';
}
